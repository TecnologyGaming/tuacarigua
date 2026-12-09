import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuLabel, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import { MessageCircle } from "lucide-react";

/**
 * Botón de WhatsApp. Con un solo contacto activo abre WhatsApp directo;
 * con varios muestra un menú para elegir el contacto.
 * `hrefFor(number)` construye el enlace (mantiene el mensaje automático de cada publicación).
 */
export const WhatsAppAction = ({ cfg, hrefFor, className, children, testid }) => {
  const contacts = cfg?.contacts?.length ? cfg.contacts : cfg?.whatsapp_number ? [{ id: "default", name: "WhatsApp", number: cfg.whatsapp_number }] : [];
  if (!contacts.length) return null;
  if (contacts.length === 1) {
    return <a href={hrefFor(contacts[0].number)} target="_blank" rel="noreferrer" data-testid={testid} className={className}>{children}</a>;
  }
  return (
    <DropdownMenu modal={false}>
      <DropdownMenuTrigger asChild>
        <button type="button" data-testid={testid} className={className}>{children}</button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="min-w-[220px]">
        <DropdownMenuLabel className="text-xs text-slate-500">¿Con quién deseas hablar?</DropdownMenuLabel>
        {contacts.map((c) => (
          <DropdownMenuItem key={c.id} asChild>
            <a href={hrefFor(c.number)} target="_blank" rel="noreferrer" data-testid={`${testid}-option-${c.id}`} className="flex items-center gap-2 cursor-pointer">
              <MessageCircle className="w-4 h-4 text-[#25D366]" />
              <span className="flex flex-col">
                <span className="font-semibold text-[#0B2A5B]">{c.name}</span>
                <span className="text-xs text-slate-500">+{c.number}</span>
              </span>
            </a>
          </DropdownMenuItem>
        ))}
      </DropdownMenuContent>
    </DropdownMenu>
  );
};
