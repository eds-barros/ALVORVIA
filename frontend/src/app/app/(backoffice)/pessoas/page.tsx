import { ClipboardCheck, Plus, Users } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";

import { PageHeader } from "@/components/layout/page-header";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { FilterBar } from "@/components/ui/filter-bar";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import type { components } from "@/lib/api/schema";
import { formatDate } from "@/lib/format";
import { CHANGES } from "@/lib/my-data";
import { formatCpf, ROLE_LABELS, rolesLabel } from "@/lib/people";
import { param, queryString, type SearchParams } from "@/lib/server/params";
import { getTenantAccess, loadOrRedirect, requirePermission } from "@/lib/server/session";

export const metadata: Metadata = { title: "Pessoas" };

type PersonListItem = components["schemas"]["PersonList"];

/** Cadastro único de pessoas: alunos, responsáveis, professores e funcionários (RF-CAD-001). */
export default async function PeoplePage({
  searchParams,
}: {
  searchParams: Promise<SearchParams>;
}) {
  const [access, params] = await Promise.all([getTenantAccess(), searchParams]);
  requirePermission(access, "people.person.view");
  const canManage = access.permissions.includes("people.person.manage");
  const q = param(params, "q", 100);
  const role = param(params, "role", 20);
  const people = await loadOrRedirect<PersonListItem[]>(`people/${queryString({ q, role })}`);

  return (
    <>
      <PageHeader
        title="Pessoas"
        description="Cadastro único: a mesma pessoa pode ser aluno, responsável, professor e funcionário."
        actions={
          canManage ? (
            <>
              <Button asChild variant="secondary">
                <Link href={CHANGES}>
                  <ClipboardCheck aria-hidden="true" />
                  Alterações pedidas
                </Link>
              </Button>
              <Button asChild>
                <Link href="/app/pessoas/nova">
                  <Plus aria-hidden="true" />
                  Nova pessoa
                </Link>
              </Button>
            </>
          ) : undefined
        }
      />
      <FilterBar clearHref="/app/pessoas">
        <label className="flex flex-col gap-1 text-sm sm:w-80">
          <span className="font-medium">Buscar</span>
          <Input name="q" defaultValue={q} placeholder="Nome, nome social, CPF ou RA" />
        </label>
        <label className="flex flex-col gap-1 text-sm sm:w-48">
          <span className="font-medium">Papel</span>
          <Select name="role" defaultValue={role}>
            <option value="">Todos</option>
            {Object.entries(ROLE_LABELS).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </Select>
        </label>
      </FilterBar>
      {people.length === 0 ? (
        <EmptyState
          icon={Users}
          title={q || role ? "Nenhuma pessoa encontrada" : "Nenhuma pessoa cadastrada"}
          description={
            q || role
              ? "Revise a busca ou limpe os filtros."
              : "Cadastre a primeira pessoa para começar."
          }
        />
      ) : (
        <Table caption="Pessoas cadastradas">
          <THead>
            <tr>
              <Th>Nome</Th>
              <Th>Nascimento</Th>
              <Th>CPF</Th>
              <Th>RA</Th>
              <Th>Papéis</Th>
            </tr>
          </THead>
          <TBody>
            {people.map((p) => (
              <tr key={p.id}>
                <Td>
                  <Link
                    href={`/app/pessoas/${p.id}`}
                    className="text-link font-medium underline-offset-2 hover:underline"
                  >
                    {p.display_name}
                  </Link>
                  {p.social_name ? (
                    <span className="text-text-muted block text-xs">Nome civil: {p.full_name}</span>
                  ) : null}
                </Td>
                <Td>{formatDate(p.birth_date)}</Td>
                <Td className="font-mono text-xs">{formatCpf(p.cpf)}</Td>
                <Td className="font-mono text-xs">{p.registration_number ?? "—"}</Td>
                <Td>{rolesLabel(p.roles)}</Td>
              </tr>
            ))}
          </TBody>
        </Table>
      )}
      {people.length >= 100 ? (
        <p className="text-text-muted mt-2 text-sm">Exibindo os 100 primeiros. Refine a busca.</p>
      ) : null}
    </>
  );
}
