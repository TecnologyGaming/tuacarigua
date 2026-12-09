from dotenv import load_dotenv
from pathlib import Path

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

import asyncio
import os
import logging
import uuid
from datetime import datetime, timezone, timedelta
from typing import List, Optional, Literal

import bcrypt
import jwt
import requests
from fastapi import FastAPI, APIRouter, Query, HTTPException, Request, Depends, UploadFile, File, Response
from starlette.middleware.cors import CORSMiddleware
import base64
import json
import firebase_admin
from firebase_admin import credentials, firestore_async
from google.cloud.firestore_v1.base_query import FieldFilter
from pydantic import BaseModel, Field, ConfigDict

firebase_admin.initialize_app(credentials.Certificate(json.loads(base64.b64decode(os.environ["FIREBASE_CREDENTIALS_B64"]))))
fdb = firestore_async.client()
LISTINGS = fdb.collection("listings")
USERS = fdb.collection("users")
FILES = fdb.collection("files")
ATTEMPTS = fdb.collection("login_attempts")

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


async def all_listings() -> list[dict]:
    return [d.to_dict() async for d in LISTINGS.stream()]


async def get_doc(ref) -> Optional[dict]:
    snap = await ref.get()
    return snap.to_dict() if snap.exists else None

# ---------- Storage ----------
import mimetypes

APP_NAME = "tuacarigua"
STORAGE_DIR = Path(os.environ.get("STORAGE_DIR", "/app/uploads")).resolve()


def init_storage(force=False):
    STORAGE_DIR.mkdir(parents=True, exist_ok=True)


def local_path(path):
    target = (STORAGE_DIR / path).resolve()
    if not target.is_relative_to(STORAGE_DIR):
        raise ValueError("Ruta no permitida")
    return target


def put_object(path, data, content_type):
    target = local_path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    return {"path": path, "size": len(data)}


def get_object(path):
    target = local_path(path)
    ct = mimetypes.guess_type(str(target))[0]
    return target.read_bytes(), ct or "application/octet-stream"

# ---------- Auth ----------
JWT_ALGORITHM = "HS256"


def hash_password(p: str) -> str:
    return bcrypt.hashpw(p.encode(), bcrypt.gensalt()).decode()


def verify_password(p: str, h: str) -> bool:
    return bcrypt.checkpw(p.encode(), h.encode())


def create_access_token(user_id: str, email: str) -> str:
    payload = {"sub": user_id, "email": email, "type": "access",
               "exp": datetime.now(timezone.utc) + timedelta(hours=12)}
    return jwt.encode(payload, os.environ["JWT_SECRET"], algorithm=JWT_ALGORITHM)


async def get_admin(request: Request) -> dict:
    token = request.cookies.get("access_token")
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        token = auth_header[7:]
    if not token:
        raise HTTPException(401, "No autenticado")
    try:
        payload = jwt.decode(token, os.environ["JWT_SECRET"], algorithms=[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise HTTPException(401, "Sesión expirada")
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Token inválido")
    user = await get_doc(USERS.document(payload.get("email", "")))
    if not user or user.get("id") != payload.get("sub") or user.get("role") != "admin":
        raise HTTPException(401, "No autorizado")
    user.pop("password_hash", None)
    return user

# ---------- Models ----------
Category = Literal["inmuebles", "vehiculos", "otros"]
Currency = Literal["USD", "Bs"]


class ListingIn(BaseModel):
    title: str = Field(min_length=3)
    category: Category
    type: str
    price: float = Field(ge=0)
    currency: Currency = "USD"
    zone: str
    description: str = ""
    images: List[str] = []
    featured: bool = False
    sold: bool = False
    bedrooms: Optional[int] = None
    bathrooms: Optional[int] = None
    area_m2: Optional[float] = None
    year: Optional[int] = None
    km: Optional[int] = None
    brand: Optional[str] = None


class Listing(ListingIn):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class ListingPatch(BaseModel):
    featured: Optional[bool] = None
    sold: Optional[bool] = None


class LoginIn(BaseModel):
    email: str
    password: str

# ---------- App ----------
app = FastAPI()
api = APIRouter(prefix="/api")


@api.get("/")
async def root():
    return {"message": "TUACARIGUA.COM API"}


@api.get("/config")
async def config():
    contacts = await public_contacts()
    return {"whatsapp_number": contacts[0]["number"], "contacts": contacts}


@api.get("/listings", response_model=List[Listing])
async def list_listings(
    category: Optional[Category] = None, type: Optional[str] = None, zone: Optional[str] = None,
    currency: Optional[Currency] = None, min_price: Optional[float] = None, max_price: Optional[float] = None,
    q: Optional[str] = None, featured: Optional[bool] = None, hide_sold: bool = False,
    sort: Literal["recent", "price_asc", "price_desc"] = "recent", limit: int = Query(60, ge=1, le=200),
):
    eq = {"category": category, "type": type, "zone": zone, "currency": currency, "featured": featured}
    ql = q.lower() if q else None

    def ok(d: dict) -> bool:
        if any(v is not None and d.get(k) != v for k, v in eq.items()):
            return False
        if hide_sold and d.get("sold"):
            return False
        if min_price is not None and d.get("price", 0) < min_price:
            return False
        if max_price is not None and d.get("price", 0) > max_price:
            return False
        if ql and not any(ql in (d.get(k) or "").lower() for k in ("title", "description", "zone")):
            return False
        return True

    docs = [d for d in await all_listings() if ok(d)]
    if sort == "recent":
        docs.sort(key=lambda d: d.get("created_at", ""), reverse=True)
        docs.sort(key=lambda d: bool(d.get("sold")))
    else:
        docs.sort(key=lambda d: d.get("price", 0), reverse=(sort == "price_desc"))
        docs.sort(key=lambda d: d.get("currency") != "USD")
    return [Listing(**d) for d in docs[:limit]]


@api.get("/listings/{listing_id}", response_model=Listing)
async def get_listing(listing_id: str):
    d = await get_doc(LISTINGS.document(listing_id))
    if not d:
        raise HTTPException(404, "Anuncio no encontrado")
    return Listing(**d)


@api.get("/zones", response_model=List[str])
async def zones():
    return sorted({d.get("zone") for d in await all_listings() if d.get("zone")})


@api.get("/sitemap.xml")
async def sitemap():
    base = os.environ["SITE_URL"].rstrip("/")
    urls = "".join(f"<url><loc>{base}/anuncio/{d['id']}</loc><lastmod>{d.get('created_at', '')[:10]}</lastmod></url>"
                   for d in await all_listings() if not d.get("sold"))
    xml = f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>'
    return Response(content=xml, media_type="application/xml")


@api.get("/files/{path:path}")
async def serve_file(path: str):
    snaps = [s async for s in FILES.where(filter=FieldFilter("storage_path", "==", path)).limit(1).stream()]
    rec = snaps[0].to_dict() if snaps else None
    if not rec or rec.get("is_deleted"):
        raise HTTPException(404, "Archivo no encontrado")
    try:
        data, ct = await asyncio.to_thread(get_object, path)
    except Exception as e:
        logger.error(f"get_object failed {path}: {e}")
        raise HTTPException(502, "No se pudo cargar la imagen")
    return Response(content=data, media_type=rec.get("content_type") or ct,
                    headers={"Cache-Control": "public, max-age=86400"})

# ---------- Auth routes ----------
@api.post("/auth/login")
async def login(body: LoginIn, request: Request):
    email = body.email.strip().lower()
    att_ref = ATTEMPTS.document(email)
    att = await get_doc(att_ref)
    now = datetime.now(timezone.utc)
    if att and att.get("count", 0) >= 5 and att.get("locked_until") and datetime.fromisoformat(att["locked_until"]) > now:
        raise HTTPException(429, "Demasiados intentos. Intenta en 15 minutos.")
    user = await get_doc(USERS.document(email))
    if not user or not verify_password(body.password, user["password_hash"]):
        count = (att.get("count", 0) if att else 0) + 1
        upd = {"count": count}
        if count >= 5:
            upd["locked_until"] = (now + timedelta(minutes=15)).isoformat()
        await att_ref.set(upd, merge=True)
        raise HTTPException(401, "Correo o contraseña incorrectos")
    await att_ref.delete()
    token = create_access_token(user["id"], email)
    return {"token": token, "user": {"id": user["id"], "email": email, "name": user.get("name"), "role": user["role"]}}


@api.get("/auth/me")
async def me(admin: dict = Depends(get_admin)):
    return admin

# ---------- Admin routes ----------
@api.get("/admin/stats")
async def stats(_: dict = Depends(get_admin)):
    docs = await all_listings()
    return {
        "total": len(docs),
        "sold": sum(1 for d in docs if d.get("sold")),
        "featured": sum(1 for d in docs if d.get("featured")),
        **{c: sum(1 for d in docs if d.get("category") == c) for c in ("inmuebles", "vehiculos", "otros")},
    }


@api.post("/admin/listings", response_model=Listing)
async def create_listing(body: ListingIn, _: dict = Depends(get_admin)):
    listing = Listing(**body.model_dump())
    await LISTINGS.document(listing.id).set(listing.model_dump())
    return listing


@api.put("/admin/listings/{listing_id}", response_model=Listing)
async def update_listing(listing_id: str, body: ListingIn, _: dict = Depends(get_admin)):
    ref = LISTINGS.document(listing_id)
    if not (await ref.get()).exists:
        raise HTTPException(404, "Anuncio no encontrado")
    await ref.update(body.model_dump())
    return Listing(**await get_doc(ref))


@api.patch("/admin/listings/{listing_id}", response_model=Listing)
async def patch_listing(listing_id: str, body: ListingPatch, _: dict = Depends(get_admin)):
    ref = LISTINGS.document(listing_id)
    if not (await ref.get()).exists:
        raise HTTPException(404, "Anuncio no encontrado")
    upd = body.model_dump(exclude_none=True)
    if upd:
        await ref.update(upd)
    return Listing(**await get_doc(ref))


@api.delete("/admin/listings/{listing_id}")
async def delete_listing(listing_id: str, _: dict = Depends(get_admin)):
    ref = LISTINGS.document(listing_id)
    if not (await ref.get()).exists:
        raise HTTPException(404, "Anuncio no encontrado")
    await ref.delete()
    return {"ok": True}


ALLOWED_IMG = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp", "image/gif": "gif"}


@api.post("/admin/upload")
async def upload(file: UploadFile = File(...), _: dict = Depends(get_admin)):
    ct = file.content_type or ""
    if ct not in ALLOWED_IMG:
        raise HTTPException(400, "Formato no permitido. Usa JPG, PNG, WEBP o GIF.")
    data = await file.read()
    if len(data) > 10 * 1024 * 1024:
        raise HTTPException(400, "La imagen supera 10 MB")
    path = f"{APP_NAME}/listings/{uuid.uuid4()}.{ALLOWED_IMG[ct]}"
    result = await asyncio.to_thread(put_object, path, data, ct)
    fid = str(uuid.uuid4())
    await FILES.document(fid).set({"id": fid, "storage_path": result["path"], "original_filename": file.filename,
                               "content_type": ct, "size": result.get("size"), "is_deleted": False,
                               "created_at": datetime.now(timezone.utc).isoformat()})
    return {"url": f"/api/files/{result['path']}"}


# ---------- Publicidad (banners) ----------
import re
from io import BytesIO
from urllib.parse import urlparse
from PIL import Image
from pydantic import field_validator

BANNERS = fdb.collection("banners")
SETTINGS = fdb.collection("settings")
BannerSlot = Literal["cintillo", "fijo1", "fijo2", "fijo3"]
BANNER_SLOTS = ("cintillo", "fijo1", "fijo2", "fijo3")
LOCAL_FILE_PREFIX = f"/api/files/{APP_NAME}/"


def clean_link(v: Optional[str]) -> Optional[str]:
    if v is None:
        return None
    v = v.strip()
    if not v:
        return None
    if len(v) > 500:
        raise ValueError("El enlace es demasiado largo (máximo 500 caracteres)")
    p = urlparse(v)
    if p.scheme not in ("http", "https") or not p.netloc or "." not in p.netloc or re.search(r"\s", v):
        raise ValueError("El enlace debe comenzar con http:// o https:// y ser una dirección válida")
    return v


def clean_image(v: Optional[str]) -> Optional[str]:
    if v is None:
        return None
    v = v.strip()
    if not v.startswith(LOCAL_FILE_PREFIX) or ".." in v:
        raise ValueError("La imagen debe subirse desde el panel administrativo")
    return v


class BannerIn(BaseModel):
    slot: BannerSlot
    image: str
    link: Optional[str] = None
    title: str = Field("", max_length=80)
    active: bool = True

    @field_validator("link")
    @classmethod
    def _link(cls, v):
        return clean_link(v)

    @field_validator("image")
    @classmethod
    def _image(cls, v):
        return clean_image(v)


class BannerUpdate(BaseModel):
    image: Optional[str] = None
    link: Optional[str] = None
    title: Optional[str] = Field(None, max_length=80)
    active: Optional[bool] = None

    @field_validator("link")
    @classmethod
    def _link(cls, v):
        return clean_link(v)

    @field_validator("image")
    @classmethod
    def _image(cls, v):
        return clean_image(v)


class BannerReorder(BaseModel):
    slot: BannerSlot
    ids: List[str]


async def local_file_exists(url: str) -> bool:
    path = url[len("/api/files/"):]
    snaps = [s async for s in FILES.where(filter=FieldFilter("storage_path", "==", path)).limit(1).stream()]
    return bool(snaps) and not snaps[0].to_dict().get("is_deleted")


async def all_banners() -> list[dict]:
    docs = [d.to_dict() async for d in BANNERS.stream()]
    docs.sort(key=lambda d: (d.get("order", 0), d.get("created_at", "")))
    return docs


@api.get("/banners")
async def public_banners():
    out = {s: [] for s in BANNER_SLOTS}
    try:
        docs = await all_banners()
    except Exception as e:
        logger.error(f"banners read failed: {e}")
        return out
    for d in docs:
        if d.get("active") and d.get("slot") in out and d.get("image"):
            out[d["slot"]].append({"id": d["id"], "image": d["image"], "link": d.get("link"), "title": d.get("title", "")})
    return out


@api.get("/admin/banners")
async def admin_banners(_: dict = Depends(get_admin)):
    return await all_banners()


@api.post("/admin/banners/upload")
async def upload_banner_image(file: UploadFile = File(...), _: dict = Depends(get_admin)):
    ct = file.content_type or ""
    if ct not in ALLOWED_IMG:
        raise HTTPException(400, "Formato no permitido. Usa JPG, PNG, WEBP o GIF.")
    data = await file.read()
    if len(data) > 10 * 1024 * 1024:
        raise HTTPException(400, "La imagen supera 10 MB")
    try:
        with Image.open(BytesIO(data)) as im:
            width, height = im.size
            im.verify()
    except Exception:
        raise HTTPException(400, "El archivo no es una imagen válida")
    path = f"{APP_NAME}/banners/{uuid.uuid4()}.{ALLOWED_IMG[ct]}"
    result = await asyncio.to_thread(put_object, path, data, ct)
    fid = str(uuid.uuid4())
    await FILES.document(fid).set({"id": fid, "storage_path": result["path"], "original_filename": file.filename,
                                   "content_type": ct, "size": result.get("size"), "is_deleted": False,
                                   "created_at": datetime.now(timezone.utc).isoformat()})
    return {"url": f"/api/files/{result['path']}", "width": width, "height": height}


@api.post("/admin/banners/reorder")
async def reorder_banners(body: BannerReorder, _: dict = Depends(get_admin)):
    current = [d for d in await all_banners() if d.get("slot") == body.slot]
    if sorted(body.ids) != sorted(d["id"] for d in current) or len(set(body.ids)) != len(body.ids):
        raise HTTPException(400, "La lista de banners no coincide con el espacio publicitario")
    now = datetime.now(timezone.utc).isoformat()
    await asyncio.gather(*[BANNERS.document(bid).update({"order": i, "updated_at": now}) for i, bid in enumerate(body.ids)])
    return {"ok": True}


@api.post("/admin/banners")
async def create_banner(body: BannerIn, _: dict = Depends(get_admin)):
    if not await local_file_exists(body.image):
        raise HTTPException(400, "La imagen no existe. Súbela de nuevo.")
    same = [d for d in await all_banners() if d.get("slot") == body.slot]
    now = datetime.now(timezone.utc).isoformat()
    doc = {**body.model_dump(), "title": body.title.strip(), "id": str(uuid.uuid4()),
           "order": max([d.get("order", 0) for d in same], default=-1) + 1, "created_at": now, "updated_at": now}
    await BANNERS.document(doc["id"]).set(doc)
    return doc


@api.put("/admin/banners/{banner_id}")
async def update_banner(banner_id: str, body: BannerUpdate, _: dict = Depends(get_admin)):
    ref = BANNERS.document(banner_id)
    if not (await ref.get()).exists:
        raise HTTPException(404, "Banner no encontrado")
    upd = body.model_dump(exclude_unset=True)
    if "image" in upd:
        if upd["image"] is None:
            raise HTTPException(400, "La imagen es obligatoria")
        if not await local_file_exists(upd["image"]):
            raise HTTPException(400, "La imagen no existe. Súbela de nuevo.")
    if "active" in upd and upd["active"] is None:
        upd.pop("active")
    if "title" in upd:
        upd["title"] = (upd["title"] or "").strip()
    upd["updated_at"] = datetime.now(timezone.utc).isoformat()
    await ref.update(upd)
    return await get_doc(ref)


@api.delete("/admin/banners/{banner_id}")
async def delete_banner(banner_id: str, _: dict = Depends(get_admin)):
    ref = BANNERS.document(banner_id)
    if not (await ref.get()).exists:
        raise HTTPException(404, "Banner no encontrado")
    await ref.delete()
    return {"ok": True}


# ---------- Contactos de WhatsApp ----------
CONTACTS_DOC = SETTINGS.document("contacts")


class ContactIn(BaseModel):
    id: Optional[str] = None
    name: str = Field(min_length=1, max_length=40)
    number: str
    active: bool = True
    primary: bool = False

    @field_validator("name")
    @classmethod
    def _name(cls, v):
        v = v.strip()
        if not v:
            raise ValueError("El nombre es obligatorio")
        return v

    @field_validator("number")
    @classmethod
    def _number(cls, v):
        n = re.sub(r"[\s\-().]", "", v or "")
        if n.startswith("+"):
            n = n[1:]
        if not re.fullmatch(r"[1-9]\d{7,14}", n):
            raise ValueError("Número inválido: escríbelo con el código de país, por ejemplo 584121234567")
        return n


class ContactsIn(BaseModel):
    contacts: List[ContactIn] = Field(min_length=1, max_length=3)


def fallback_contact() -> dict:
    return {"id": "default", "name": "TUACARIGUA.COM", "number": os.environ["WHATSAPP_NUMBER"], "primary": True}


async def stored_contacts() -> list[dict]:
    d = await get_doc(CONTACTS_DOC)
    return (d or {}).get("contacts", [])


async def public_contacts() -> list[dict]:
    try:
        items = [c for c in await stored_contacts() if c.get("active") and c.get("number")]
    except Exception as e:
        logger.error(f"contacts read failed: {e}")
        items = []
    if not items:
        return [fallback_contact()]
    items.sort(key=lambda c: not c.get("primary"))
    return [{"id": c["id"], "name": c["name"], "number": c["number"], "primary": bool(c.get("primary"))} for c in items]


@api.get("/admin/contacts")
async def admin_contacts(_: dict = Depends(get_admin)):
    return {"contacts": await stored_contacts(), "fallback_number": os.environ["WHATSAPP_NUMBER"]}


@api.put("/admin/contacts")
async def save_contacts(body: ContactsIn, _: dict = Depends(get_admin)):
    numbers = [c.number for c in body.contacts]
    if len(set(numbers)) != len(numbers):
        raise HTTPException(400, "Hay números de WhatsApp repetidos")
    items = []
    for c in body.contacts:
        item = c.model_dump()
        item["id"] = item["id"] or str(uuid.uuid4())
        item["primary"] = bool(item["primary"] and item["active"])
        items.append(item)
    primaries = [c for c in items if c["primary"]]
    for c in primaries[1:]:
        c["primary"] = False
    if not primaries:
        first_active = next((c for c in items if c["active"]), None)
        if first_active:
            first_active["primary"] = True
    await CONTACTS_DOC.set({"contacts": items, "updated_at": datetime.now(timezone.utc).isoformat()})
    return {"contacts": items, "fallback_number": os.environ["WHATSAPP_NUMBER"]}


app.include_router(api)
app.add_middleware(CORSMiddleware, allow_credentials=True,
                   allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
                   allow_methods=["*"], allow_headers=["*"])

# ---------- Seed ----------
U = "?crop=entropy&cs=srgb&fm=jpg&ixlib=rb-4.1.0&q=85&w=1400"
IMG = {
    "casa1": "https://images.unsplash.com/photo-1580587771525-78b9dba3b914" + U,
    "casa2": "https://images.unsplash.com/photo-1706808849780-7a04fbac83ef" + U,
    "apto": "https://images.unsplash.com/photo-1721815693498-cc28507c0ba2" + U,
    "apto_in": "https://images.unsplash.com/photo-1628592102751-ba83b0314276" + U,
    "apto_in2": "https://images.unsplash.com/photo-1613575831056-0acd5da8f085" + U,
    "terreno": "https://images.unsplash.com/photo-1667344238075-c3742c5f86a1" + U,
    "terreno2": "https://images.unsplash.com/photo-1580738204555-8686f3a2db43" + U,
    "suv": "https://images.unsplash.com/photo-1777015287086-fb9ceffbdaed" + U,
    "jeep": "https://images.unsplash.com/photo-1618353482480-61ca5a9a7879" + U,
    "moto1": "https://images.unsplash.com/photo-1609630875171-b1321377ee65" + U,
    "moto2": "https://images.unsplash.com/photo-1588627541420-fce3f661b779" + U,
    "nevera": "https://images.unsplash.com/photo-1643356472833-5b1f2cd4ca3c" + U,
}
SEED = [
    dict(title="Quinta con piscina en Urb. La Goajira", category="inmuebles", type="casa", price=120000, currency="USD", zone="Acarigua Norte",
         description="(Ejemplo) Amplia quinta de 2 plantas con piscina, 4 habitaciones, 3 baños, cocina empotrada y estacionamiento para 3 vehículos. Documentos en regla.",
         images=[IMG["casa1"], IMG["casa2"], IMG["apto_in"]], featured=True, bedrooms=4, bathrooms=3, area_m2=380),
    dict(title="Casa moderna en Araure, sector Llano Alto", category="inmuebles", type="casa", price=68000, currency="USD", zone="Araure",
         description="(Ejemplo) Casa de una planta, 3 habitaciones, 2 baños, patio trasero y tanque de agua.",
         images=[IMG["casa2"], IMG["apto_in2"]], featured=True, bedrooms=3, bathrooms=2, area_m2=210),
    dict(title="Apartamento amoblado en Residencias El Pilar", category="inmuebles", type="apartamento", price=35000, currency="USD", zone="Centro",
         description="(Ejemplo) Apartamento de 2 habitaciones, 2 baños, piso 4 con ascensor y vigilancia 24h.",
         images=[IMG["apto"], IMG["apto_in"], IMG["apto_in2"]], featured=True, bedrooms=2, bathrooms=2, area_m2=85),
    dict(title="Terreno de 1.200 m² vía Payara", category="inmuebles", type="terreno", price=18000, currency="USD", zone="Payara",
         description="(Ejemplo) Terreno plano con servicios cercanos, ideal para construcción o galpón.",
         images=[IMG["terreno"], IMG["terreno2"]], area_m2=1200),
    dict(title="Toyota 4Runner 2019 impecable", category="vehiculos", type="carro", price=38500, currency="USD", zone="Acarigua Norte",
         description="(Ejemplo) Camioneta automática, 4x4, único dueño, servicios al día.",
         images=[IMG["suv"], IMG["jeep"]], featured=True, year=2019, km=62000, brand="Toyota"),
    dict(title="Jeep Wrangler 2016", category="vehiculos", type="carro", price=27000, currency="USD", zone="Araure",
         description="(Ejemplo) Jeep 4x4 sincrónico, rines nuevos, cauchos al 80%.",
         images=[IMG["jeep"]], sold=True, year=2016, km=98000, brand="Jeep"),
    dict(title="Moto deportiva 600cc", category="vehiculos", type="moto", price=6500, currency="USD", zone="Centro",
         description="(Ejemplo) Moto deportiva en excelente estado, papeles al día.",
         images=[IMG["moto1"]], featured=True, year=2020, km=15000, brand="Kawasaki"),
    dict(title="Yamaha R1 azul", category="vehiculos", type="moto", price=9800, currency="USD", zone="Acarigua Norte",
         description="(Ejemplo) Yamaha R1 con escape deportivo y mantenimiento reciente.",
         images=[IMG["moto2"]], year=2018, km=21000, brand="Yamaha"),
    dict(title="Nevera de acero inoxidable 18 pies", category="otros", type="electrodomestico", price=14500, currency="Bs", zone="Centro",
         description="(Ejemplo) Nevera no frost con dispensador de agua, funcionando perfectamente.",
         images=[IMG["nevera"]]),
]


async def seed():
    email = os.environ["ADMIN_EMAIL"].lower()
    if not (await USERS.document(email).get()).exists:
        await USERS.document(email).set({"id": str(uuid.uuid4()), "email": email, "password_hash": hash_password(os.environ["ADMIN_PASSWORD"]),
                                   "name": "Administrador", "role": "admin", "created_at": datetime.now(timezone.utc).isoformat()})
    meta = fdb.collection("meta").document("seed")
    if not (await meta.get()).exists:
        if not [d async for d in LISTINGS.limit(1).stream()]:
            base = datetime.now(timezone.utc)
            for i, s in enumerate(SEED):
                item = Listing(**s, created_at=(base - timedelta(hours=i)).isoformat())
                await LISTINGS.document(item.id).set(item.model_dump())
        await meta.set({"seeded_at": datetime.now(timezone.utc).isoformat()})


@app.on_event("startup")
async def startup():
    await seed()
    try:
        await asyncio.to_thread(init_storage)
        logger.info("Storage initialized")
    except Exception as e:
        logger.error(f"Storage init failed: {e}")


# ---------- Open Graph ----------
from html import escape
from urllib.parse import urljoin
from fastapi.responses import HTMLResponse

@app.get("/preview/{listing_id}", response_class=HTMLResponse)
async def listing_preview(listing_id: str):
    d = await get_doc(LISTINGS.document(listing_id))
    if not d:
        raise HTTPException(404, "Anuncio no encontrado")

    base = "https://tuacarigua.com"
    url = f"{base}/anuncio/{listing_id}"

    currency = "$" if d.get("currency") == "USD" else "Bs."
    price = f"{d.get('price', 0):,.2f}".rstrip("0").rstrip(".")
    title = f"{d.get('title', '')} | {currency}{price}"
    description = d.get("description") or "Compra y venta en Tuacarigua.com"

    images = d.get("images") or []
    image = urljoin(base + "/", images[0]) if images else base + "/og-image.jpg"
    if images and images[0].startswith(("/api/files/", base + "/api/files/")):
        image = f"{base}/api/social-image/{listing_id}.jpg"


    return HTMLResponse(f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8">
<title>{escape(title)}</title>
<meta name="description" content="{escape(description[:250])}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="TUACARIGUA.COM">
<meta property="og:title" content="{escape(title)}">
<meta property="og:description" content="{escape(description[:250])}">
<meta property="og:image" content="{escape(image)}">
<meta property="og:url" content="{escape(url)}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{escape(title)}">
<meta name="twitter:image" content="{escape(image)}">
<link rel="canonical" href="{escape(url)}">
</head>
<body>
<h1>{escape(title)}</h1>
<img src="{escape(image)}" alt="{escape(title)}">
<p>{escape(description)}</p>
</body>
</html>""")



# ---------- Social Image ----------
from PIL import Image, ImageOps
from io import BytesIO

def optimize_social_image(data):
    with Image.open(BytesIO(data)) as original:
        image = ImageOps.exif_transpose(original)
        image = ImageOps.pad(
            image.convert("RGB"),
            (1200, 630),
            method=Image.Resampling.LANCZOS,
            color="#FFFFFF"
        )

        for quality in (85, 75, 65, 55, 45, 35, 25):
            output = BytesIO()
            image.save(output, format="JPEG",
                       quality=quality, optimize=True)
            if output.tell() <= 280000:
                break

        return output.getvalue()


@app.get("/api/social-image/{listing_id}.jpg")
async def social_image(listing_id: str):
    d = await get_doc(LISTINGS.document(listing_id))

    if not d or not d.get("images"):
        raise HTTPException(404, "Imagen no encontrada")

    source = d["images"][0]
    prefix = "/api/files/"

    if source.startswith("https://tuacarigua.com"):
        source = source[len("https://tuacarigua.com"):]

    if not source.startswith(prefix):
        raise HTTPException(404, "Imagen no local")

    path = source[len(prefix):]

    try:
        data, _ = await asyncio.to_thread(get_object, path)
        jpg = await asyncio.to_thread(optimize_social_image, data)
    except Exception:
        raise HTTPException(404, "Imagen no disponible")

    return Response(
        content=jpg,
        media_type="image/jpeg",
        headers={"Cache-Control": "public, max-age=3600"}
    )

