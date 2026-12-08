# TUACARIGUA.COM – PRD

## Original problem
Portal web marketplace para la marca TUACARIGUA.COM (logo adjunto): venta de inmuebles (casas, apartamentos, terrenos), vehículos, motos y otros objetos. Panel administrativo en otra URL; solo el administrador publica (fotos, descripciones). Portal público: botón "Preguntar" abre WhatsApp con link al anuncio.

## User choices
- WhatsApp: +584245245770
- Moneda: USD o Bs, el admin elige por anuncio
- Sin login para el público; solo admin
- Extras: buscador/filtros (precio, zona, tipo), destacados en portada, marcar como VENDIDO

## Architecture
- FastAPI + Firebase Cloud Firestore (proyecto 'tuacarigua'; colecciones listings, users [id=email], files, login_attempts [id=email], meta); credencial en FIREBASE_CREDENTIALS_B64; JWT Bearer admin auth (bcrypt, lockout 5 intentos/15 min por email)
- Emergent Object Storage para fotos, servidas por /api/files/{path}
- React (react-query, shadcn). Rutas: /, /buscar, /anuncio/:id, /admin (login), /admin/panel

## Implemented (2026-06)
- Home: hero con buscador, categorías, destacados, recientes
- Búsqueda con filtros (categoría, tipo, zona, moneda, precio mín/máx, texto, ocultar vendidos, orden)
- Detalle: galería, specs, WhatsApp con mensaje + link del anuncio, copiar enlace, aviso VENDIDO
- Admin: login, estadísticas, CRUD con subida múltiple de fotos/portada, toggles destacado/vendido, pestañas, búsqueda
- 9 anuncios de ejemplo (marcados "(Ejemplo)")

## 2026-12
- Migrada la base de datos de MongoDB a Firebase Firestore (9 anuncios, admin y registros de fotos copiados). Filtros/orden en Python.
- SEO: favicon/íconos desde el logo, meta description/keywords/OG/JSON-LD (RealEstateAgent), robots.txt, sitemap.xml estático + /api/sitemap.xml dinámico (SITE_URL), títulos por página, bloque de texto local en Home.

## Backlog
- P1: tasa de cambio USD/Bs para mostrar equivalente; contador de visitas
- P1: SEO/Open Graph previews para links compartidos en WhatsApp
- P2: alquiler vs venta; mapa de ubicación; marcar archivos borrados al eliminar anuncio
