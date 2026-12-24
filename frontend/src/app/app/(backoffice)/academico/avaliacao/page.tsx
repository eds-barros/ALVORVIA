import { Plus, SlidersHorizontal } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";

import { PageHeader } from "@/components/layout/page-header";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { StatusBadge } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import { FORMULAS, formatGrade, optionLabel, RECOVERIES, SCHEME_KINDS } from "@/lib/academic";
import type { components } from "@/lib/api/schema";
import {
  getTenantAccess,
  loadOrRedirect,
  requireModule,
  requirePermission,
} from "@/lib/server/session";

export const metadata: Metadata = { title: "Sistemas de avaliação" };

/** Regras de nota, conceito e parecer por matriz e série (T-171). */
export default async function SchemesPage() {
  const access = await getTenantAccess();
  requireModule(access, "academic");
  requirePermission(access, "academic.grading.manage");
  const rows = await loadOrRedirect<components["schemas"]["Scheme"][]>("academic/grading-schemes/");
  const create = (
    <Button asChild>
      <Link href="/app/academico/avaliacao/novo">
        <Plus aria-hidden="true" />
        Novo sistema
      </Link>
    </Button>
  );
  return (
    <>
      <PageHeader
        title="Sistemas de avaliação"
        description="Como cada série é avaliada: escala, médias, recuperação e nota mínima."
        breadcrumbs={[
          { label: "Diários", href: "/app/academico" },
          { label: "Sistemas de avaliação" },
        ]}
        actions={create}
      />
      {rows.length === 0 ? (
        <EmptyState
          icon={SlidersHorizontal}
          title="Nenhum sistema de avaliação"
          description="Sem ele os professores não lançam notas. Crie o primeiro e escolha as séries."
        />
      ) : (
        <Table caption="Sistemas de avaliação">
          <THead>
            <tr>
              <Th>Sistema</Th>
              <Th>Tipo</Th>
              <Th>Regras</Th>
              <Th>Vale para</Th>
              <Th>Situação</Th>
            </tr>
          </THead>
          <TBody>
            {rows.map((s) => (
              <tr key={s.id}>
                <Td>
                  <Link
                    href={`/app/academico/avaliacao/${s.id}`}
                    className="text-link font-medium underline-offset-2 hover:underline"
                  >
                    {s.name}
                  </Link>
                </Td>
                <Td>{optionLabel(SCHEME_KINDS, s.kind)}</Td>
                <Td>
                  {s.kind === "numeric"
                    ? `0 a ${formatGrade(s.max_value)} · mínimo ${formatGrade(s.passing_grade)} · ${optionLabel(FORMULAS, s.stage_formula)}`
                    : s.kind === "concept"
                      ? (s.concepts ?? []).map((c) => c.code).join(", ")
                      : "Texto por aluno"}
                  {s.kind === "numeric" ? (
                    <span className="text-text-muted block text-xs">
                      Recuperação: {optionLabel(RECOVERIES, s.recovery_policy).toLowerCase()}
                    </span>
                  ) : null}
                </Td>
                <Td>
                  {s.assignments?.length ? (
                    `${s.assignments.length} matriz(es) ou série(s)`
                  ) : (
                    <StatusBadge tone="warning">Nenhuma série</StatusBadge>
                  )}
                </Td>
                <Td>
                  <StatusBadge tone={s.is_active ? "success" : "neutral"}>
                    {s.is_active ? "Ativo" : "Inativo"}
                  </StatusBadge>
                </Td>
              </tr>
            ))}
          </TBody>
        </Table>
      )}
    </>
  );
}
