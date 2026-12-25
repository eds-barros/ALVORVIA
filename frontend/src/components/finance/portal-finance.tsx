"use client";

import { ChevronRight, Download } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { CopyButton } from "@/components/ui/copy-button";
import { InlineAlert } from "@/components/ui/inline-alert";
import { StatusBadge } from "@/components/ui/status-badge";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";
import {
  formatMonth,
  formatPercent,
  installmentStatus,
  PORTAL_FINANCE,
  type PortalInstallment,
  type PortalInstallmentDetail,
} from "@/lib/finance";
import { formatDate, formatMoney } from "@/lib/format";

const amountOf = (x: PortalInstallment) => x.paid_amount ?? x.due_today ?? x.net_amount;

function Rows({
  items,
  label,
  empty,
}: {
  items: PortalInstallment[];
  label: string;
  empty: string;
}) {
  if (items.length === 0) return <p className="text-text-muted py-4 text-sm">{empty}</p>;
  return (
    <ul aria-label={label} className="divide-border divide-y">
      {items.map((x) => {
        const status = installmentStatus(x);
        return (
          <li key={x.id}>
            <Link
              href={`${PORTAL_FINANCE}/${x.id}`}
              className="hover:bg-surface-muted flex min-h-14 items-center justify-between gap-3 py-3"
            >
              <span>
                <span className="font-medium">{x.description || formatMonth(x.competence)}</span>
                <span className="text-text-muted block text-xs">
                  {x.paid_on
                    ? `Paga em ${formatDate(x.paid_on)}`
                    : `Vencimento ${formatDate(x.due_date)}`}
                </span>
              </span>
              <span className="flex items-center gap-2">
                <span className="text-right">
                  <span className="block font-semibold tabular-nums">
                    {formatMoney(amountOf(x))}
                  </span>
                  <StatusBadge tone={status.tone}>{status.label}</StatusBadge>
                </span>
                <ChevronRight aria-hidden="true" className="text-text-muted size-5 shrink-0" />
              </span>
            </Link>
          </li>
        );
      })}
    </ul>
  );
}

/** Parcelas do aluno, para quem paga (T-410, HU-POR-002). */
export function PortalInstallments({ items }: { items: PortalInstallment[] }) {
  const open = items.filter((x) => x.status === "open");
  const paid = items.filter((x) => x.status === "paid");
  return (
    <Card>
      <CardContent className="pt-6">
        <Tabs defaultValue="open">
          <TabsList aria-label="Situação das parcelas">
            <TabsTrigger value="open">Em aberto</TabsTrigger>
            <TabsTrigger value="paid">Pagas</TabsTrigger>
            <TabsTrigger value="all">Todas</TabsTrigger>
          </TabsList>
          <TabsContent value="open">
            <Rows items={open} label="Parcelas em aberto" empty="Nenhuma parcela em aberto." />
          </TabsContent>
          <TabsContent value="paid">
            <Rows items={paid} label="Parcelas pagas" empty="Nenhuma parcela paga." />
          </TabsContent>
          <TabsContent value="all">
            <Rows items={items} label="Todas as parcelas" empty="Nenhuma parcela." />
          </TabsContent>
        </Tabs>
      </CardContent>
    </Card>
  );
}

const POLL_MS = 3000;
/** Depois disso, a emissão segue no servidor e a tela para de consultar. */
const POLL_LIMIT = 20;

function RequestCharge({ item }: { item: PortalInstallmentDetail }) {
  const { run, pending, error } = useAction();
  const failed = item.charge_state === "failed";
  return (
    <div className="flex flex-col gap-3">
      {error || failed ? (
        <InlineAlert tone="danger" title="Não foi possível gerar a cobrança">
          {error?.detail ??
            (item.charge_error === "payer_without_cpf"
              ? "Falta o seu CPF no cadastro. Procure a secretaria."
              : "Tente de novo. Se continuar, procure a escola.")}
        </InlineAlert>
      ) : null}
      <p className="text-text-muted text-sm">
        {item.is_overdue
          ? "O PIX sai com a multa e os juros de hoje e vale só hoje."
          : "Você recebe o código PIX e o boleto na hora."}
      </p>
      <Button
        size="lg"
        loading={pending}
        onClick={() => void run(() => bff("POST", `finance/portal/installments/${item.id}/charge`))}
      >
        {item.is_overdue ? "Gerar PIX" : "Gerar PIX e boleto"}
      </Button>
    </div>
  );
}

function PaymentOptions({ item }: { item: PortalInstallmentDetail }) {
  return (
    <>
      {item.pix_payload ? (
        <Card>
          <CardHeader>
            <CardTitle>PIX</CardTitle>
          </CardHeader>
          <CardContent className="flex flex-col items-start gap-4">
            {item.is_day_only ? (
              <InlineAlert tone="warning" title="Este PIX vale só hoje">
                Amanhã, gere outro com o valor atualizado.
              </InlineAlert>
            ) : null}
            {/* eslint-disable-next-line @next/next/no-img-element -- imagem embutida, sem otimização */}
            <img
              src={item.pix_qr}
              alt="QR Code do PIX desta parcela"
              className="size-52 rounded-md border bg-white p-2"
            />
            <CopyButton
              size="lg"
              value={item.pix_payload}
              success="Código copiado. Cole no app do seu banco."
            >
              Copiar código PIX
            </CopyButton>
          </CardContent>
        </Card>
      ) : null}
      {item.digitable_line ? (
        <Card>
          <CardHeader>
            <CardTitle>Boleto</CardTitle>
          </CardHeader>
          <CardContent className="flex flex-col items-start gap-4">
            <p className="font-mono text-sm break-all">{item.digitable_line}</p>
            <div className="flex flex-wrap gap-2">
              <CopyButton
                variant="secondary"
                size="lg"
                value={item.digitable_line}
                success="Linha digitável copiada."
              >
                Copiar linha
              </CopyButton>
              {item.bank_slip_url ? (
                <Button asChild variant="secondary" size="lg">
                  <a href={item.bank_slip_url} target="_blank" rel="noopener noreferrer">
                    <Download aria-hidden="true" />
                    Abrir boleto em PDF
                  </a>
                </Button>
              ) : null}
            </div>
          </CardContent>
        </Card>
      ) : null}
    </>
  );
}

/** Parcela com PIX e boleto (T-411, HU-FIN-002). */
export function PortalInstallmentPanel({ item }: { item: PortalInstallmentDetail }) {
  const router = useRouter();
  const [polls, setPolls] = useState(0);
  const state = item.charge_state;
  const waiting = state === "queued" && polls < POLL_LIMIT;

  useEffect(() => {
    if (!waiting) return;
    const timer = setTimeout(() => {
      setPolls((n) => n + 1);
      router.refresh();
    }, POLL_MS);
    return () => clearTimeout(timer);
  }, [waiting, polls, router]);

  const status = installmentStatus(item);
  const lines: [string, string][] = [
    ["Parcela", formatMoney(item.net_amount)],
    ...(Number(item.punctuality_amount)
      ? [
          ["Desconto até o vencimento", `- ${formatMoney(item.punctuality_amount)}`] as [
            string,
            string,
          ],
        ]
      : []),
    ...(Number(item.charges_amount)
      ? [["Multa e juros até hoje", formatMoney(item.charges_amount)] as [string, string]]
      : []),
  ];

  return (
    <div className="flex flex-col gap-4">
      <Card>
        <CardHeader>
          <CardTitle className="flex flex-wrap items-center justify-between gap-2">
            <span className="text-2xl tabular-nums">{formatMoney(amountOf(item))}</span>
            <StatusBadge tone={status.tone}>{status.label}</StatusBadge>
          </CardTitle>
        </CardHeader>
        <CardContent className="flex flex-col gap-3 text-sm">
          <p>
            Vencimento em {formatDate(item.due_date)}
            {item.paid_on ? ` · paga em ${formatDate(item.paid_on)}` : ""}
          </p>
          {item.status === "open" && lines.length > 1 ? (
            <dl className="border-border rounded-md border p-3">
              {lines.map(([label, value]) => (
                <div key={label} className="flex justify-between gap-4">
                  <dt className="text-text-muted">{label}</dt>
                  <dd className="tabular-nums">{value}</dd>
                </div>
              ))}
            </dl>
          ) : null}
          {item.status === "open" && !item.is_overdue && Number(item.late_fee_pct) > 0 ? (
            <p className="text-text-muted">
              Depois do vencimento: multa de {formatPercent(item.late_fee_pct)} e juros de{" "}
              {formatPercent(item.late_interest_pct)} ao mês.
            </p>
          ) : null}
        </CardContent>
      </Card>
      {state === "available" || state === "failed" ? <RequestCharge item={item} /> : null}
      {state === "queued" ? (
        <InlineAlert tone="info" title="Gerando o PIX e o boleto">
          {waiting
            ? "Isso costuma levar alguns segundos."
            : "Está demorando mais que o normal. Volte em alguns minutos."}
        </InlineAlert>
      ) : null}
      {state === "review" ? (
        <InlineAlert tone="info" title="Pagamento em conferência">
          Recebemos um pagamento desta parcela, e a escola está conferindo. Não pague de novo.
        </InlineAlert>
      ) : null}
      {state === "unavailable" ? (
        <InlineAlert tone="info" title="Pagamento online indisponível">
          Procure a escola para saber como pagar.
        </InlineAlert>
      ) : null}
      {state === "ready" ? <PaymentOptions item={item} /> : null}
    </div>
  );
}
