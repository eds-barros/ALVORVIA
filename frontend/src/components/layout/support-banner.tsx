import { InlineAlert } from "@/components/ui/inline-alert";

/** Aviso permanente durante o acesso temporário do suporte (HU-PLT-005). */
export function SupportBanner() {
  return (
    <InlineAlert tone="info" title="Acesso de suporte" className="mb-4">
      Você está na instituição por autorização temporária do administrador. O acesso é somente
      leitura e todas as ações ficam registradas na auditoria.
    </InlineAlert>
  );
}
