"use client";

import { Check } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { StatusBadge } from "@/components/ui/status-badge";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";
import { formatDate, formatDateTime } from "@/lib/format";
import { measureText, type PortalOccurrence } from "@/lib/occurrences";

function badge(item: PortalOccurrence) {
  if (item.status === "cancelled") return <StatusBadge tone="neutral">Cancelada</StatusBadge>;
  if (item.can_acknowledge) return <StatusBadge tone="warning">Pede sua ciência</StatusBadge>;
  if (item.acknowledged_at) return <StatusBadge tone="success">Ciente</StatusBadge>;
  return null;
}

/** Uma ocorrência comunicada pela escola, com o botão de ciência (RF-EAD-002). */
export function PortalOccurrenceCard({ item }: { item: PortalOccurrence }) {
  const { run, pending, error } = useAction();
  const cancelled = item.status === "cancelled";
  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex flex-wrap items-center gap-2">
          {item.type_name}
          {badge(item)}
        </CardTitle>
        <CardDescription>
          {formatDate(item.occurred_on)}, comunicada em {formatDateTime(item.published_at)}
        </CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col items-start gap-3 text-sm">
        {cancelled ? (
          <p>A escola cancelou esta ocorrência. Ela não vale mais e fica aqui só como histórico.</p>
        ) : null}
        <p className="break-words whitespace-pre-line">{item.family_message}</p>
        {item.measure === "none" ? null : (
          <p>
            <span className="text-text-muted">Medida:</span> {measureText(item)}
          </p>
        )}
        {item.acknowledged_at ? (
          <p className="text-text-muted">
            Você deu ciência em {formatDateTime(item.acknowledged_at)}.
          </p>
        ) : null}
        {item.can_acknowledge ? (
          <>
            <Button
              size="lg"
              loading={pending}
              aria-label={`Estou ciente: ${item.type_name}, ${formatDate(item.occurred_on)}`}
              onClick={() =>
                void run(() => bff("POST", `pedagogical/portal/occurrences/${item.id}/acknowledge`))
              }
            >
              <Check aria-hidden="true" />
              Estou ciente
            </Button>
            <p className="text-text-muted">
              Confirma que você leu. Se não concordar, fale com a escola.
            </p>
          </>
        ) : null}
        {error ? (
          <p role="alert" className="text-danger">
            {error.detail}
          </p>
        ) : null}
      </CardContent>
    </Card>
  );
}
