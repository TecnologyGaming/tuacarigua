import { useEffect } from "react";

const DEFAULT_TITLE = "TUACARIGUA.COM | Casas, apartamentos, terrenos, carros y motos en venta en Acarigua";

const setMeta = (sel, attr, value) => {
  const el = document.head.querySelector(sel);
  if (el && value) el.setAttribute(attr, value);
};

export const useSeo = ({ title, description, image } = {}) => {
  useEffect(() => {
    const full = title ? `${title} | TUACARIGUA.COM` : DEFAULT_TITLE;
    const prevDesc = document.head.querySelector('meta[name="description"]')?.getAttribute("content");
    document.title = full;
    setMeta('meta[name="description"]', "content", description);
    setMeta('meta[property="og:title"]', "content", full);
    setMeta('meta[property="og:description"]', "content", description);
    setMeta('meta[property="og:image"]', "content", image);
    setMeta('link[rel="canonical"]', "href", window.location.href);
    return () => {
      document.title = DEFAULT_TITLE;
      setMeta('meta[name="description"]', "content", prevDesc);
    };
  }, [title, description, image]);
};
