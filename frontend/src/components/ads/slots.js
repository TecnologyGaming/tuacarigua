export const AD_SLOTS = [
  {
    key: "cintillo",
    label: "Cintillo rotativo",
    where: "Página de inicio · debajo del buscador principal",
    w: 1200,
    h: 200,
    rotating: true,
    rule: "Con dos o más imágenes activas rota automáticamente cada 5 segundos. Con una sola queda fija. Sin imágenes activas el cintillo se oculta.",
  },
  {
    key: "fijo1",
    label: "Banner fijo Nº 1",
    where: "Página de inicio · debajo de las categorías",
    w: 1200,
    h: 250,
    rule: "Se muestra la primera imagen activa de la lista. Sin imágenes activas el espacio se oculta.",
  },
  {
    key: "fijo2",
    label: "Banner fijo Nº 2",
    where: "Página de inicio · debajo de los anuncios destacados",
    w: 1200,
    h: 250,
    rule: "Se muestra la primera imagen activa de la lista. Sin imágenes activas el espacio se oculta.",
  },
  {
    key: "fijo3",
    label: "Banner fijo Nº 3",
    where: "Detalle de cada publicación · debajo de la información",
    w: 1200,
    h: 250,
    rule: "Es global: aparece igual en todas las publicaciones. Se muestra la primera imagen activa. Sin imágenes activas se oculta.",
  },
];

export const slotInfo = (key) => AD_SLOTS.find((s) => s.key === key);

// Proporción exacta de la medida recomendada; la imagen se muestra completa (object-contain).
export const ratioStyle = (key) => {
  const s = slotInfo(key);
  return { aspectRatio: `${s.w} / ${s.h}` };
};

export const isValidLink = (v) => !v || /^https?:\/\/[^\s/?#]+\.[^\s]+$/i.test(v.trim());
