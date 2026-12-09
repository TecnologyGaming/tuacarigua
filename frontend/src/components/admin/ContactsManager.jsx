import { useEffect, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, Trash2, Star, MessageCircle, Info } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import { api, errMsg } from "@/lib/api";

const MAX = 3;
const clean = (n) => (n || "").replace(/[\s\-().]/g, "").replace(/^\+/, "");
const validNumber = (n) => /^[1-9]\d{7,14}$/.test(clean(n));
const uid = () => `new-${Math.random().toString(36).slice(2, 9)}`;

export default function ContactsManager() {
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["admin-contacts"], queryFn: async () => (await api.get("/admin/contacts")).data });
  const [rows, setRows] = useState(null);
  const [saving, setSaving] = useState(false);
  const [dirty, setDirty] = useState(false);

  useEffect(() => {
    if (!q.data) return;
    setRows(q.data.contacts.length ? q.data.contacts.map((c) => ({ ...c })) :
      [{ id: uid(), name: "Principal", number: q.data.fallback_number, active: true, primary: true }]);
    setDirty(!q.data.contacts.length);
  }, [q.data]);

  const set = (id, patch) => { setRows((r) => r.map((c) => (c.id === id ? { ...c, ...patch } : c))); setDirty(true); };
  const setPrimary = (id) => { setRows((r) => r.map((c) => ({ ...c, primary: c.id === id, ...(c.id === id && { active: true }) }))); setDirty(true); };
  const add = () => { setRows((r) => [...r, { id: uid(), name: "", number: "", active: true, primary: !r.some((c) => c.primary && c.active) }]); setDirty(true); };
  const remove = (id) => { setRows((r) => r.filter((c) => c.id !== id)); setDirty(true); };

  const errors = (rows || []).map((c) => ({ name: !c.name.trim(), number: !validNumber(c.number) }));
  const dupes = new Set((rows || []).map((c) => clean(c.number)).filter((n, i, a) => n && a.indexOf(n) !== i));
  const invalid = !rows?.length || errors.some((e) => e.name || e.number) || dupes.size > 0;
  const activeCount = (rows || []).filter((c) => c.active).length;

  const save = async () => {
    setSaving(true);
    try {
      const body = { contacts: rows.map(({ id, name, number, active, primary }) => ({ id: id.startsWith("new-") ? null : id, name: name.trim(), number, active, primary })) };
      const { data } = await api.put("/admin/contacts", body);
      qc.setQueryData(["admin-contacts"], data);
      qc.invalidateQueries({ queryKey: ["config"] });
      toast.success("Contactos guardados");
    } catch (e) { toast.error(errMsg(e)); }
    setSaving(false);
  };

  return (
    <div data-testid="contacts-manager">
      <h1 className="text-3xl font-extrabold tracking-tight text-[#0B2A5B]">Configuración de contacto</h1>
      <p className="mt-1 text-sm text-slate-500">Números de WhatsApp que ven los visitantes. Con un solo número activo se abre WhatsApp directamente; con varios, el visitante elige con quién hablar.</p>
      {q.isLoading && <p className="mt-8 text-slate-500">Cargando...</p>}
      {q.isError && <p className="mt-8 text-red-600">{errMsg(q.error)}</p>}
      {rows && (
        <div className="mt-8 bg-white rounded-2xl border border-slate-200 p-5 md:p-6">
          <div className="space-y-3">
            {rows.map((c, i) => (
              <div key={c.id} data-testid={`contact-row-${i}`} className={`grid gap-3 md:grid-cols-[1fr_1fr_auto] items-start rounded-xl border p-3 ${c.active ? "border-slate-200" : "border-dashed border-slate-300 bg-slate-50"}`}>
                <label className="flex flex-col gap-1">
                  <span className="text-[11px] font-semibold text-slate-600">Nombre visible</span>
                  <Input data-testid={`contact-name-${i}`} maxLength={40} value={c.name} placeholder="Ej: Ventas, Inmuebles, Vehículos" onChange={(e) => set(c.id, { name: e.target.value })}
                    className={errors[i].name ? "border-red-400" : ""} />
                  {errors[i].name && <span className="text-[11px] text-red-600">El nombre es obligatorio</span>}
                </label>
                <label className="flex flex-col gap-1">
                  <span className="text-[11px] font-semibold text-slate-600">Número de WhatsApp (con código de país)</span>
                  <Input data-testid={`contact-number-${i}`} inputMode="tel" value={c.number} placeholder="584121234567" onChange={(e) => set(c.id, { number: e.target.value })}
                    className={errors[i].number || dupes.has(clean(c.number)) ? "border-red-400" : ""} />
                  {errors[i].number && <span className="text-[11px] text-red-600">Número inválido. Ej: 584121234567</span>}
                  {!errors[i].number && dupes.has(clean(c.number)) && <span className="text-[11px] text-red-600">Número repetido</span>}
                </label>
                <div className="flex flex-wrap items-center gap-2 md:pt-5">
                  <label className="flex items-center gap-2 text-xs font-semibold text-slate-600">
                    <Switch data-testid={`contact-active-${i}`} checked={c.active} onCheckedChange={(v) => set(c.id, { active: v, ...(!v && { primary: false }) })} /> {c.active ? "Activo" : "Inactivo"}
                  </label>
                  <Button type="button" size="sm" variant={c.primary ? "default" : "outline"} data-testid={`contact-primary-${i}`} onClick={() => setPrimary(c.id)}
                    className={`rounded-full ${c.primary ? "bg-[#FF6A00] hover:bg-[#E05D00]" : ""}`}>
                    <Star className="w-3.5 h-3.5 mr-1" /> {c.primary ? "Principal" : "Hacer principal"}
                  </Button>
                  <Button type="button" size="icon" variant="ghost" title="Eliminar" data-testid={`contact-delete-${i}`} onClick={() => remove(c.id)} className="text-red-600 hover:text-red-700"><Trash2 className="w-4 h-4" /></Button>
                </div>
              </div>
            ))}
          </div>
          {!rows.length && <p className="text-sm text-red-600">Debe existir al menos un número. Para usar solo el número de respaldo, desactívalos en lugar de eliminarlos.</p>}
          <div className="mt-4 flex flex-wrap items-center gap-3">
            <Button type="button" variant="outline" data-testid="contact-add" disabled={rows.length >= MAX} onClick={add} className="rounded-full">
              <Plus className="w-4 h-4 mr-1" /> Agregar número {rows.length >= MAX && "(máximo 3)"}
            </Button>
            <Button type="button" data-testid="contact-save" disabled={invalid || saving || !dirty} onClick={save} className="rounded-full bg-[#FF6A00] hover:bg-[#E05D00] font-bold px-6">
              {saving ? "Guardando..." : "Guardar contactos"}
            </Button>
          </div>
          <div className="mt-5 flex gap-2 rounded-xl bg-slate-50 p-3 text-xs text-slate-600">
            <Info className="w-4 h-4 shrink-0 text-[#0B2A5B]" />
            <span>
              {activeCount === 0 ? "No hay números activos: " : "Si desactivas todos los números, "}el portal usará el número de respaldo del servidor
              (<b className="inline-flex items-center gap-1"><MessageCircle className="w-3 h-3" />+{q.data.fallback_number}</b>). Los mensajes automáticos de cada publicación se mantienen.
            </span>
          </div>
        </div>
      )}
    </div>
  );
}
