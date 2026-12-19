import type { Metadata } from "next";

import { GrantSupportForm, RevokeSupportButton } from "@/components/access/support-grants";
import { PageHeader } from "@/components/layout/page-header";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { StatusBadge } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import type { components } from "@/lib/api/schema";
import { formatDateTime } from "@/lib/format";
import { getTenantAccess, loadOrRedirect, requirePermission } from "@/lib/server/session";

export const metadata: Metadata = { title: "Acesso do suporte" };

type Grant = components["schemas"]["SupportGrant"];

/** Duração máxima da autorização (A VALIDAR; espelha `SUPPORT_GRANT_MAX_HOURS` do backend). */
const SUPPORT_GRANT_MAX_HOURS = 72;

function grantState(grant: Grant, now: number = Date.now()) {
  if (grant.revoked_at) return { label: "Revogado", tone: "neutral" as const, active: false };
  if (new Date(grant.expires_at).getTime() <= now) {
    return { label: "Expirado", tone: "neutral" as const, active: false };
  }
  return { label: "Ativo", tone: "warning" as const, active: true };
}

/** T-176: autorizar e acompanhar o acesso temporário do suporte da plataforma. */
export default async function SupportAccessPage() {
  const access = await getTenantAccess();
  requirePermission(access, "access.support_grant.manage");
  const grants = await loadOrRedirect<Grant[]>("access/support-grants/");

  return (
    <>
      <PageHeader
        title="Acesso do suporte"
        description="Autorize a equipe do ALVORVIA a consultar a instituição durante um atendimento. O acesso é somente leitura, exige verificação em duas etapas e fica registrado na auditoria."
      />
      <div className="flex flex-col gap-6">
        <Card>
          <CardHeader>
            <CardTitle>Nova autorização</CardTitle>
          </CardHeader>
          <CardContent>
            <GrantSupportForm maxHours={SUPPORT_GRANT_MAX_HOURS} />
          </CardContent>
        </Card>
        <section aria-labelledby="historico-suporte" className="flex flex-col gap-3">
          <h2 id="historico-suporte" className="font-semibold">
            Autorizações
          </h2>
          {grants.length === 0 ? (
            <p className="text-text-muted text-sm">Nenhuma autorização concedida.</p>
          ) : (
            <Table caption="Autorizações de acesso do suporte">
              <THead>
                <tr>
                  <Th>Atendente</Th>
                  <Th>Chamado</Th>
                  <Th>Início</Th>
                  <Th>Até</Th>
                  <Th>Situação</Th>
                  <Th>Ações</Th>
                </tr>
              </THead>
              <TBody>
                {grants.map((grant) => {
                  const state = grantState(grant);
                  return (
                    <tr key={grant.id}>
                      <Td>{grant.support_user_name || "—"}</Td>
                      <Td>{grant.ticket_reference}</Td>
                      <Td>{formatDateTime(grant.starts_at)}</Td>
                      <Td>{formatDateTime(grant.revoked_at ?? grant.expires_at)}</Td>
                      <Td>
                        <StatusBadge tone={state.tone}>{state.label}</StatusBadge>
                      </Td>
                      <Td>
                        {state.active ? (
                          <RevokeSupportButton grantId={grant.id} name={grant.support_user_name} />
                        ) : null}
                      </Td>
                    </tr>
                  );
                })}
              </TBody>
            </Table>
          )}
        </section>
      </div>
    </>
  );
}
