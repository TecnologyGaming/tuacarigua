import { useCallback, useEffect, useRef, useState } from "react";
import useEmblaCarousel from "embla-carousel-react";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { imgUrl } from "@/lib/api";
import { useBanners } from "@/hooks/useConfig";
import { ratioStyle, slotInfo } from "@/components/ads/slots";

const ROTATE_MS = 5000;
const PAUSE_MS = 8000;

const AdImage = ({ b, slot, eager }) => {
  const img = (
    <img src={imgUrl(b.image)} alt={b.title || "Publicidad"} loading={eager ? "eager" : "lazy"} draggable={false}
      className="w-full h-full object-contain select-none" />
  );
  return (
    <div className="relative w-full overflow-hidden rounded-2xl bg-slate-100" style={ratioStyle(slot)}>
      {b.link ? (
        <a href={b.link} target="_blank" rel="noopener noreferrer sponsored" data-testid={`ad-link-${b.id}`} className="block w-full h-full">{img}</a>
      ) : img}
    </div>
  );
};

const AdCarousel = ({ items, slot }) => {
  const [ref, emblaApi] = useEmblaCarousel({ loop: true, duration: 32 });
  const [sel, setSel] = useState(0);
  const pausedUntil = useRef(0);
  const hovering = useRef(false);
  const pause = useCallback(() => { pausedUntil.current = Date.now() + PAUSE_MS; }, []);

  useEffect(() => {
    if (!emblaApi) return undefined;
    const onSelect = () => setSel(emblaApi.selectedScrollSnap());
    onSelect();
    emblaApi.on("select", onSelect).on("reInit", onSelect).on("pointerDown", pause);
    return () => { emblaApi.off("select", onSelect).off("reInit", onSelect).off("pointerDown", pause); };
  }, [emblaApi, pause]);

  useEffect(() => {
    if (!emblaApi) return undefined;
    const t = setInterval(() => {
      if (hovering.current || document.hidden || Date.now() < pausedUntil.current) return;
      emblaApi.scrollNext();
    }, ROTATE_MS);
    return () => clearInterval(t);
  }, [emblaApi]);

  const go = (fn) => { pause(); fn(); };

  return (
    <div className="relative group" data-testid={`ad-carousel-${slot}`}
      onMouseEnter={() => { hovering.current = true; }} onMouseLeave={() => { hovering.current = false; pause(); }}
      onFocus={pause} onTouchStart={pause}>
      <div className="overflow-hidden rounded-2xl" ref={ref}>
        <div className="flex touch-pan-y">
          {items.map((b, i) => (
            <div key={b.id} className="flex-[0_0_100%] min-w-0" aria-roledescription="slide" aria-label={`${i + 1} de ${items.length}`}>
              <AdImage b={b} slot={slot} eager={i === 0} />
            </div>
          ))}
        </div>
      </div>
      <button type="button" aria-label="Anterior" data-testid={`ad-prev-${slot}`} onClick={() => go(() => emblaApi?.scrollPrev())}
        className="absolute left-1.5 sm:left-2 top-1/2 -translate-y-1/2 w-6 h-6 sm:w-8 sm:h-8 rounded-full bg-white/80 hover:bg-white text-[#0B2A5B] shadow grid place-items-center opacity-70 sm:opacity-0 sm:group-hover:opacity-100 focus:opacity-100 transition-opacity">
        <ChevronLeft className="w-4 h-4" />
      </button>
      <button type="button" aria-label="Siguiente" data-testid={`ad-next-${slot}`} onClick={() => go(() => emblaApi?.scrollNext())}
        className="absolute right-1.5 sm:right-2 top-1/2 -translate-y-1/2 w-6 h-6 sm:w-8 sm:h-8 rounded-full bg-white/80 hover:bg-white text-[#0B2A5B] shadow grid place-items-center opacity-70 sm:opacity-0 sm:group-hover:opacity-100 focus:opacity-100 transition-opacity">
        <ChevronRight className="w-4 h-4" />
      </button>
      <div className="absolute bottom-2 left-1/2 -translate-x-1/2 flex gap-1.5">
        {items.map((b, i) => (
          <button key={b.id} type="button" aria-label={`Ir a la publicidad ${i + 1}`} data-testid={`ad-dot-${slot}-${i}`}
            onClick={() => go(() => emblaApi?.scrollTo(i))}
            className={`h-1.5 rounded-full shadow-[0_0_3px_rgba(0,0,0,0.55)] transition-all ${i === sel ? "w-5 bg-white" : "w-1.5 bg-white/55 hover:bg-white/90"}`} />
        ))}
      </div>
    </div>
  );
};

/** Vista del espacio publicitario. `items` = banners activos ya ordenados. Devuelve null si no hay. */
export const AdView = ({ slot, items }) => {
  if (!items?.length) return null;
  if (slotInfo(slot).rotating && items.length > 1) return <AdCarousel items={items} slot={slot} />;
  return <AdImage b={items[0]} slot={slot} eager />;
};

/** Espacio publicitario público: si no hay banners activos no renderiza nada (sin huecos). */
export default function AdSlot({ slot, className = "" }) {
  const { data } = useBanners();
  const items = data?.[slot];
  if (!items?.length) return null;
  return (
    <section data-testid={`ad-slot-${slot}`} aria-label="Publicidad" className={className}>
      <p className="mb-1.5 text-[10px] uppercase tracking-[0.2em] font-semibold text-slate-400">Publicidad</p>
      <AdView slot={slot} items={items} />
    </section>
  );
}
