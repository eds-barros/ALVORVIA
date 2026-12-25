"use client";

import { Send } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/dialog";
import { InlineAlert } from "@/components/ui/inline-alert";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";
import type { Debtor, DebtorNotice } from "@/lib/finance";

const RESULT: Record<
  DebtorNotice["outcome"],
  { tone: "success" | "warning"; title: string; text: string }
> = {
  sent: {
    tone: "success",
    title: "Lembrete enviado",
    text: "O próximo só pode sair amanhã.",
  },
  no_access: {
    tone: "warning",
    title: "Nada foi enviado",
    text: "Esta pessoa não tem acesso ao portal. Fale por telefone ou crie o acesso no cadastro.",
  },
  muted: {
    tone: "warning",
    title: "Nada foi enviado",
    text: "Esta pessoa desativou os lembretes de pagamento. Fale por telefone.",
  },
};

/** Lembrete manual com todas as parcelas vencidas do responsável (HU-FIN-005). */
export function ReminderButton({ debtor }: { debtor: Debtor }) {
  const { run, pending, error, setError } = useAction();
  const [open, setOpen] = useState(false);
  const [outcome, setOutcome] = useState<DebtorNotice["outcome"] | null>(null);
  const result = outcome ? RESULT[outcome] : null;

  function toggle(value: boolean) {
    setOpen(value);
    setError(null);
    if (value) setOutcome(null);
  }

  async function confirm() {
    if (result) return toggle(false);
    const response = await run<{ outcome: DebtorNotice["outcome"] }>(() =>
      bff("POST", `finance/delinquency/${debtor.payer_id}/reminder`),
    );
    if (response.ok) setOutcome(response.data.outcome);
  }

  return (
    <>
      <Button
        variant="secondary"
        size="sm"
        disabled={!debtor.can_remind}
        aria-label={`Enviar lembrete para ${debtor.payer_name}`}
        title={debtor.can_remind ? undefined : "Já recebeu um lembrete hoje"}
        onClick={() => toggle(true)}
      >
        <Send aria-hidden="true" />
        Lembrar
      </Button>
      <ConfirmDialog
        open={open}
        onOpenChange={toggle}
        title="Enviar lembrete"
        consequence={`${debtor.payer_name} recebe uma mensagem com as parcelas vencidas e os valores de hoje. Só um lembrete por dia.`}
        confirmLabel={result ? "Concluir" : "Enviar"}
        cancelLabel="Voltar"
        loading={pending}
        onConfirm={() => void confirm()}
      >
        {error ? (
          <InlineAlert tone="danger" title="Não foi possível enviar">
            {error.detail}
          </InlineAlert>
        ) : null}
        {result ? (
          <InlineAlert tone={result.tone} title={result.title}>
            {result.text}
          </InlineAlert>
        ) : null}
      </ConfirmDialog>
    </>
  );
}
