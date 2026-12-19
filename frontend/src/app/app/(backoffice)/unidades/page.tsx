import { Building2, Plus } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";

import { PageHeader } from "@/components/layout/page-header";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { StatusBadge } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import type { components } from "@/lib/api/schema";
import { unitKindLabel, unitLevels } from "@/lib/institution";
import { getTenantAccess, loadOrRedirect, requirePermission } from "@/lib/server/session";

export const metadata: Metadata = { title: "Unidades" };

type Unit = components["schemas"]["Unit"];

/** Unidades, campi e polos da instituição (HU-NUC-001). */
export default async function UnitsPage() {
  const access = await getTenantAccess();
  requirePermission(access, "institution.unit.view");
  const canManage = access.permissions.includes("institution.unit.manage");
  const units = await loadOrRedirect<Unit[]>("institution/units/");
  const names = new Map(units.map((u) => [u.id, u.name]));

  return (
    <>
      <PageHeader
        title="Unidades"
        description="Escolas, campi e polos. O nível de ensino define as estruturas acadêmicas disponíveis."
        actions={
          canManage ? (
            <Button asChild>
              <Link href="/app/unidades/nova">
                <Plus aria-hidden="true" />
                Nova unidade
              </Link>
            </Button>
          ) : undefined
        }
      />
      {units.length === 0 ? (
        <EmptyState
          icon={Building2}
          title="Nenhuma unidade cadastrada"
          description="Cadastre a primeira unidade para organizar períodos letivos e calendário."
        />
      ) : (
        <Table caption="Unidades da instituição">
          <THead>
            <tr>
              <Th>Código</Th>
              <Th>Unidade</Th>
              <Th>Tipo</Th>
              <Th>Níveis</Th>
              <Th>Situação</Th>
            </tr>
          </THead>
          <TBody>
            {units.map((unit) => (
              <tr key={unit.id}>
                <Td className="font-mono text-xs">{unit.code}</Td>
                <Td>
                  <a
                    href={`/app/unidades/${unit.id}`}
                    className="text-link font-medium underline-offset-2 hover:underline"
                  >
                    {unit.name}
                  </a>
                  {unit.parent_id ? (
                    <span className="text-text-muted block text-xs">
                      Vinculada a {names.get(unit.parent_id) ?? "outra unidade"}
                    </span>
                  ) : null}
                </Td>
                <Td>{unitKindLabel(unit.kind)}</Td>
                <Td>{unitLevels(unit)}</Td>
                <Td>
                  <StatusBadge tone={unit.is_active ? "success" : "neutral"}>
                    {unit.is_active ? "Em operação" : "Inativa"}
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
