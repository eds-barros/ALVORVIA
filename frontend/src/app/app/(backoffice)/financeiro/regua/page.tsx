import type { Metadata } from "next";
import Link from "next/link";

import { DunningSteps } from "@/components/finance/dunning-steps";
import { PageHeader } from "@/components/layout/page-header";
import { InlineAlert } from "@/components/ui/inline-alert";
import { DELINQUENCY, FINANCE, type Dunning } from "@/lib/finance";
import {
  getTenantAccess,
  loadOrRedirect,
  requireModule,
  requirePermission,
} from "@/lib/server/session";

export const metadata: Metadata = { title: "Régua de cobrança" };

/** Lembretes automáticos de pagamento (HU-FIN-005, RN-FIN-009). */
export default async function DunningPage() {
  const access = await getTenantAccess();
  requireModule(access, "finance");
  requirePermission(access, "finance.dunning.manage");
  const can = (permission: string) => access.permissions.includes(permission);
  const data = await loadOrRedirect<Dunning>("finance/dunning/");
  const isOn = data.steps.some((s) => s.is_active);
  return (
    <>
      <PageHeader
        title="Régua de cobrança"
        description="Lembretes automáticos antes e depois do vencimento."
        breadcrumbs={[
          can("finance.installment.view")
            ? { label: "Financeiro", href: FINANCE }
            : { label: "Financeiro" },
          { label: "Régua de cobrança" },
        ]}
      />
      <div className="flex flex-col gap-6">
        <InlineAlert
          tone={isOn ? "info" : "warning"}
          title={
            isOn
              ? `Os lembretes saem das ${data.start_hour}h às ${data.end_hour}h${data.weekdays_only ? ", de segunda a sexta" : ", todos os dias"}`
              : "Nenhum lembrete automático está saindo"
          }
        >
          {isOn ? (
            <>
              Eles vão para quem paga, por e-mail e notificação, conforme a escolha de cada pessoa.
              {can("institution.parameter.view") ? (
                <>
                  {" "}
                  <Link href="/app/parametros" className="text-link underline">
                    Mudar o horário em Parâmetros
                  </Link>
                </>
              ) : null}
            </>
          ) : (
            "Confira os textos e ative as etapas que a escola quer usar."
          )}
        </InlineAlert>
        <DunningSteps items={data.steps} />
        <section aria-labelledby="dunning-recent">
          <h2 id="dunning-recent" className="mb-1 text-base font-semibold">
            Últimos 30 dias
          </h2>
          <p className="text-sm">
            {data.sent} parcela(s) com aviso enviado, {data.no_access} sem envio porque o
            responsável não tem acesso ao portal e {data.muted} sem envio porque ele desativou os
            lembretes.
          </p>
          {can("finance.delinquency.view") ? (
            <Link href={DELINQUENCY} className="text-link text-sm underline">
              Ver quem está em atraso
            </Link>
          ) : null}
        </section>
      </div>
    </>
  );
}
