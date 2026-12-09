import { useRef, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowDown, ArrowUp, ImagePlus, Loader2, RefreshCw, Trash2, ExternalLink, Ruler, EyeOff } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import { AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle } from "@/components/ui/alert-dialog";
import { api, errMsg, imgUrl } from "@/lib/api";
import { AD_SLOTS, isValidLink, ratioStyle } from "@/components/ads/slots";
import { AdView } from "@/components/ads/AdSlot";

const ACCEPT = "image/jpeg,image/png,image/webp,image/gif";
const MAX_MB = 10;

const checkFile = (file) => {
  if (!ACCEPT.split(",").includes(file.type)) { toast.error("Formato no permitido. Usa JPG, PNG, WEBP o GIF."); return false; }
  if (file.size > MAX_MB * 1024 * 1024) { toast.error(`La imagen supera ${MAX_MB} MB`); return false; }
  return true;
};

const uploadImage = async (file, slot) => {
  const fd = new FormData();
  fd.append("file", file);
  const { data } = await api.post("/admin/banners/upload", fd);
  const want = slot.w / slot.h;
  const got = data.width / data.height;
  if (Math.abs(got - want) / want > 0.1) {
    toast.warning(`La imagen mide ${data.width} × ${data.height} px. La medida recomendada es ${slot.w} × ${slot.h} px; se mostrará completa, con bordes de fondo.`);
  }
  return data.url;
};

const FilePicker = ({ onFile, children, testid, ...btn }) => {
  const ref = useRef();
  return (
    <>
      <Button type="button" {...btn} data-testid={testid} onClick={() => ref.current.click()}>{children}</Button>
      <input ref={ref} type="file" accept={ACCEPT} hidden data-testid={`${testid}-input`}
        onChange={(e) => { const f = e.target.files?.[0]; e.target.value = ""; if (f && checkFile(f)) onFile(f); }} />
    </>
  );
};

const BannerRow = ({ b, slot, index, count, onMove, onChanged, onDelete }) => {
  const [title, setTitle] = useState(b.title || "");
  const [link, setLink] = useState(b.link || "");
  const [busy, setBusy] = useState(false);
  const dirty = title !== (b.title || "") || link !== (b.link || "");
  const linkOk = isValidLink(link);

  const update = async (patch, msg) => {
    setBusy(true);
    try { await api.put(`/admin/banners/${b.id}`, patch); toast.success(msg); onChanged(); } catch (e) { toast.error(errMsg(e)); }
    setBusy(false);
  };
  const replace = async (file) => {
    setBusy(true);
    try { const url = await uploadImage(file, slot); await api.put(`/admin/banners/${b.id}`, { image: url }); toast.success("Imagen reemplazada"); onChanged(); } catch (e) { toast.error(errMsg(e)); }
    setBusy(false);
  };

  return (
    <div data-testid={`banner-row-${b.id}`} className={`flex flex-col lg:flex-row gap-4 rounded-xl border p-3 ${b.active ? "border-slate-200 bg-white" : "border-dashed border-slate-300 bg-slate-50"}`}>
      <div className="lg:w-72 shrink-0">
        <div className="relative w-full rounded-lg overflow-hidden bg-slate-100" style={ratioStyle(slot.key)}>
          <img src={imgUrl(b.image)} alt="" className={`w-full h-full object-contain ${b.active ? "" : "opacity-50 grayscale"}`} />
          <span className="absolute top-1.5 left-1.5 bg-black/60 text-white text-[10px] font-bold px-1.5 py-0.5 rounded">#{index + 1}</span>
          {!b.active && <span className="absolute top-1.5 right-1.5 bg-slate-700 text-white text-[10px] font-bold px-1.5 py-0.5 rounded">INACTIVO</span>}
        </div>
      </div>
      <div className="flex-1 grid sm:grid-cols-2 gap-3 content-start">
        <label className="flex flex-col gap-1">
          <span className="text-[11px] font-semibold text-slate-600">Anunciante / nombre (opcional)</span>
          <Input data-testid={`banner-title-${b.id}`} maxLength={80} value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Ej: Ferretería El Centro" />
        </label>
        <label className="flex flex-col gap-1">
          <span className="text-[11px] font-semibold text-slate-600">Enlace de destino (opcional)</span>
          <Input data-testid={`banner-link-${b.id}`} value={link} onChange={(e) => setLink(e.target.value)} placeholder="https://..."
            className={linkOk ? "" : "border-red-400 focus-visible:ring-red-400"} />
          {!linkOk && <span className="text-[11px] text-red-600">Debe comenzar con http:// o https://</span>}
        </label>
        <div className="sm:col-span-2 flex flex-wrap items-center gap-2">
          <label className="flex items-center gap-2 text-xs font-semibold text-slate-600 mr-2">
            <Switch data-testid={`banner-active-${b.id}`} checked={b.active} disabled={busy} onCheckedChange={(v) => update({ active: v }, v ? "Banner activado" : "Banner desactivado")} />
            {b.active ? "Activo" : "Inactivo"}
          </label>
          <Button size="sm" data-testid={`banner-save-${b.id}`} disabled={!dirty || !linkOk || busy} onClick={() => update({ title, link }, "Cambios guardados")}
            className="rounded-full bg-[#0B2A5B] hover:bg-[#0B2A5B]/90">Guardar</Button>
          <FilePicker size="sm" variant="outline" className="rounded-full" disabled={busy} testid={`banner-replace-${b.id}`} onFile={replace}>
            {busy ? <Loader2 className="w-3.5 h-3.5 mr-1 animate-spin" /> : <RefreshCw className="w-3.5 h-3.5 mr-1" />} Reemplazar
          </FilePicker>
          {b.link && <Button asChild size="icon" variant="ghost" title="Abrir enlace"><a href={b.link} target="_blank" rel="noopener noreferrer"><ExternalLink className="w-4 h-4" /></a></Button>}
          <div className="flex gap-1 ml-auto">
            <Button size="icon" variant="ghost" title="Subir" data-testid={`banner-up-${b.id}`} disabled={index === 0 || busy} onClick={() => onMove(index, -1)}><ArrowUp className="w-4 h-4" /></Button>
            <Button size="icon" variant="ghost" title="Bajar" data-testid={`banner-down-${b.id}`} disabled={index === count - 1 || busy} onClick={() => onMove(index, 1)}><ArrowDown className="w-4 h-4" /></Button>
            <Button size="icon" variant="ghost" title="Eliminar" data-testid={`banner-delete-${b.id}`} disabled={busy} onClick={() => onDelete(b)} className="text-red-600 hover:text-red-700"><Trash2 className="w-4 h-4" /></Button>
          </div>
        </div>
      </div>
    </div>
  );
};

const SlotCard = ({ slot, items, refresh, onDelete }) => {
  const [adding, setAdding] = useState(false);
  const active = items.filter((b) => b.active);
  const shown = slot.rotating ? active : active.slice(0, 1);

  const add = async (file) => {
    setAdding(true);
    try {
      const url = await uploadImage(file, slot);
      await api.post("/admin/banners", { slot: slot.key, image: url, active: true });
      toast.success("Imagen agregada");
      refresh();
    } catch (e) { toast.error(errMsg(e)); }
    setAdding(false);
  };
  const move = async (i, dir) => {
    const ids = items.map((b) => b.id);
    [ids[i], ids[i + dir]] = [ids[i + dir], ids[i]];
    try { await api.post("/admin/banners/reorder", { slot: slot.key, ids }); refresh(); } catch (e) { toast.error(errMsg(e)); }
  };

  return (
    <section data-testid={`slot-card-${slot.key}`} className="bg-white rounded-2xl border border-slate-200 p-5 md:p-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h2 className="font-display text-xl font-extrabold text-[#0B2A5B]">{slot.label}</h2>
          <p className="text-sm text-slate-500">{slot.where}</p>
        </div>
        <span data-testid={`slot-size-${slot.key}`} className="inline-flex items-center gap-1.5 text-xs font-bold text-[#FF6A00] bg-[#FF6A00]/10 px-3 py-1.5 rounded-full">
          <Ruler className="w-3.5 h-3.5" /> Medida recomendada: {slot.w} × {slot.h} px
        </span>
      </div>
      <p className="mt-3 text-xs text-slate-500">{slot.rule} Formatos: JPG, PNG, WEBP o GIF (máx. {MAX_MB} MB). La imagen se muestra completa, sin recortes ni deformaciones.</p>

      <div className="mt-5">
        <p className="text-[11px] uppercase tracking-wider font-semibold text-slate-500 mb-2">Vista previa en el portal</p>
        {shown.length ? (
          <div data-testid={`slot-preview-${slot.key}`}><AdView slot={slot.key} items={shown} /></div>
        ) : (
          <div data-testid={`slot-hidden-${slot.key}`} className="rounded-2xl border-2 border-dashed border-slate-200 text-slate-400 text-sm grid place-items-center py-6 gap-1">
            <EyeOff className="w-5 h-5" /> Sin imágenes activas: este espacio está oculto en el portal.
          </div>
        )}
      </div>

      <div className="mt-5 space-y-3">
        {items.map((b, i) => (
          <BannerRow key={`${b.id}-${b.updated_at}`} b={b} slot={slot} index={i} count={items.length} onMove={move} onChanged={refresh} onDelete={onDelete} />
        ))}
      </div>
      <FilePicker testid={`slot-add-${slot.key}`} disabled={adding} className="mt-4 rounded-full bg-[#FF6A00] hover:bg-[#E05D00] font-bold" onFile={add}>
        {adding ? <Loader2 className="w-4 h-4 mr-2 animate-spin" /> : <ImagePlus className="w-4 h-4 mr-2" />}
        {items.length ? "Agregar otra imagen" : "Cargar imagen"}
      </FilePicker>
    </section>
  );
};

export default function AdsManager() {
  const qc = useQueryClient();
  const [deleting, setDeleting] = useState(null);
  const q = useQuery({ queryKey: ["admin-banners"], queryFn: async () => (await api.get("/admin/banners")).data });
  const refresh = () => { qc.invalidateQueries({ queryKey: ["admin-banners"] }); qc.invalidateQueries({ queryKey: ["banners"] }); };
  const remove = async () => {
    try { await api.delete(`/admin/banners/${deleting.id}`); toast.success("Imagen eliminada"); refresh(); } catch (e) { toast.error(errMsg(e)); }
    setDeleting(null);
  };

  return (
    <div data-testid="ads-manager">
      <h1 className="text-3xl font-extrabold tracking-tight text-[#0B2A5B]">Publicidad</h1>
      <p className="mt-1 text-sm text-slate-500">Administra los espacios publicitarios del portal. Los cambios se ven de inmediato, sin reiniciar nada.</p>
      {q.isLoading && <p className="mt-8 text-slate-500">Cargando...</p>}
      {q.isError && <p className="mt-8 text-red-600">{errMsg(q.error)}</p>}
      {q.data && (
        <div className="mt-8 space-y-6">
          {AD_SLOTS.map((s) => (
            <SlotCard key={s.key} slot={s} items={q.data.filter((b) => b.slot === s.key)} refresh={refresh} onDelete={setDeleting} />
          ))}
        </div>
      )}
      <AlertDialog open={!!deleting} onOpenChange={(o) => !o && setDeleting(null)}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>¿Eliminar esta imagen publicitaria?</AlertDialogTitle>
            <AlertDialogDescription>{deleting?.title ? `“${deleting.title}”` : "La imagen"} dejará de mostrarse en el portal.</AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel data-testid="banner-delete-cancel">Cancelar</AlertDialogCancel>
            <AlertDialogAction data-testid="banner-delete-confirm" onClick={remove} className="bg-red-600 hover:bg-red-700">Eliminar</AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  );
}
