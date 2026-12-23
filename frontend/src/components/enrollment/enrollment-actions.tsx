"use client";

import { Ban, CheckCircle2 } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";

/** Efetivar ou cancelar a matrícula pendente (HU-MAT-002). */
export function EnrollmentActions({
  id,
  studentName,
  blocked = false,
}: {
  id: string;
  studentName: string;
  /** Há exigências pendentes (RN-MAT-006); a lista aparece na página. */
  blocked?: boolean;
}) {
  const [target, setTarget] = useState<"confirm" | "cancel" | null>(null);
  const [reason, setReason] = useState("");
  const { run, pending, error, setError } = useAction();

  async function submit() {
    const result = await run(() =>
      target === "confirm"
        ? bff("POST", `enrollment/enrollments/${id}/confirm`)
        : bff("POST", `enrollment/enrollments/${id}/cancel`, { reason }),
    );
    if (result.ok) setTarget(null);
  }

  return (
    <span className="inline-flex flex-wrap gap-2">
      <Button variant="secondary" onClick={() => setTarget("cancel")}>
        <Ban aria-hidden="true" />
        Cancelar matrícula
      </Button>
      <Button onClick={() => setTarget("confirm")} disabled={blocked}>
        <CheckCircle2 aria-hidden="true" />
        Efetivar matrícula
      </Button>
      {target ? (
        <ConfirmDialog
          open
          onOpenChange={(value) => {
            if (!value) setTarget(null);
            setError(null);
          }}
          title={target === "confirm" ? "Efetivar a matrícula?" : "Cancelar a matrícula?"}
          consequence={
            error
              ? error.detail
              : target === "confirm"
                ? `${studentName} passa a aluno ativo, entra em todas as turmas-disciplina da turma e o Financeiro é avisado para gerar as parcelas.`
                : "A vaga é liberada. O registro continua no histórico com o motivo."
          }
          confirmLabel={target === "confirm" ? "Efetivar" : "Cancelar matrícula"}
          cancelLabel="Voltar"
          destructive={target === "cancel"}
          loading={pending}
          confirmDisabled={target === "cancel" && !reason.trim()}
          onConfirm={submit}
        >
          {target === "cancel" ? (
            <label className="mt-3 flex flex-col gap-1 text-sm">
              <span className="font-medium">Motivo</span>
              <Input
                value={reason}
                onChange={(e) => setReason(e.target.value)}
                maxLength={1000}
                required
              />
            </label>
          ) : null}
        </ConfirmDialog>
      ) : null}
    </span>
  );
}
