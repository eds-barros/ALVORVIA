import { DoorOpen } from "lucide-react";
import type { Metadata } from "next";

import { DeleteButton, RoomFormDialog } from "@/components/curriculum/catalog";
import { PageHeader } from "@/components/layout/page-header";
import { EmptyState } from "@/components/ui/empty-state";
import { Field } from "@/components/ui/field";
import { FilterBar } from "@/components/ui/filter-bar";
import { Select } from "@/components/ui/select";
import { StatusBadge } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import type { components } from "@/lib/api/schema";
import { roomKindLabel } from "@/lib/curriculum";
import { isUuid, param, queryString, type SearchParams } from "@/lib/server/params";
import { getTenantAccess, loadOrRedirect, requirePermission } from "@/lib/server/session";

export const metadata: Metadata = { title: "Salas e espaços" };

type Room = components["schemas"]["Room"];
type UnitOption = components["schemas"]["UnitOption"];

/** Salas, laboratórios e espaços por unidade, com capacidade e recursos (RF-CAD-015). */
export default async function RoomsPage({ searchParams }: { searchParams: Promise<SearchParams> }) {
  const [access, params] = await Promise.all([getTenantAccess(), searchParams]);
  requirePermission(access, "curriculum.room.view");
  const canManage = access.permissions.includes("curriculum.room.manage");
  const unitParam = param(params, "unit_id", 36);
  const unit_id = isUuid(unitParam) ? unitParam : "";
  const [rooms, units] = await Promise.all([
    loadOrRedirect<Room[]>(`curriculum/rooms/${queryString({ unit_id })}`),
    loadOrRedirect<UnitOption[]>("institution/units/options/"),
  ]);
  const unitName = new Map(units.map((u) => [u.id, u.name]));

  return (
    <>
      <PageHeader
        title="Salas e espaços"
        description="Salas de aula, laboratórios e demais espaços de cada unidade."
        actions={canManage ? <RoomFormDialog units={units} /> : undefined}
      />
      <FilterBar clearHref="/app/salas">
        <Field id="filter-unit" label="Unidade" optional className="sm:w-56">
          {(control) => (
            <Select {...control} name="unit_id" defaultValue={unit_id}>
              <option value="">Todas</option>
              {units.map((u) => (
                <option key={u.id} value={u.id}>
                  {u.name}
                </option>
              ))}
            </Select>
          )}
        </Field>
      </FilterBar>
      {rooms.length === 0 ? (
        <EmptyState
          icon={DoorOpen}
          title="Nenhuma sala encontrada"
          description={
            units.length === 0
              ? "Cadastre uma unidade antes de cadastrar salas."
              : "Ajuste o filtro ou cadastre uma nova sala."
          }
        />
      ) : (
        <Table caption="Salas e espaços">
          <THead>
            <tr>
              <Th>Sala</Th>
              <Th>Unidade</Th>
              <Th>Tipo</Th>
              <Th>Capacidade</Th>
              <Th>Recursos</Th>
              <Th>Situação</Th>
              {canManage ? <Th>Ações</Th> : null}
            </tr>
          </THead>
          <TBody>
            {rooms.map((r) => (
              <tr key={r.id}>
                <Td>
                  <span className="font-medium">{r.name}</span>
                  <span className="text-text-muted block text-xs">{r.code}</span>
                </Td>
                <Td>{unitName.get(r.unit_id) ?? "—"}</Td>
                <Td>{roomKindLabel(r.kind)}</Td>
                <Td>{r.capacity}</Td>
                <Td>
                  {[...r.resources, ...(r.is_accessible ? ["acessível"] : [])].join(", ") || "—"}
                </Td>
                <Td>
                  <StatusBadge tone={r.is_active ? "success" : "neutral"}>
                    {r.is_active ? "Disponível" : "Indisponível"}
                  </StatusBadge>
                </Td>
                {canManage ? (
                  <Td>
                    <span className="inline-flex items-center">
                      <RoomFormDialog units={units} initial={r} />
                      <DeleteButton
                        path={`curriculum/rooms/${r.id}`}
                        name={r.name}
                        consequence="A sala deixa de aparecer nos cadastros. O histórico é mantido."
                      />
                    </span>
                  </Td>
                ) : null}
              </tr>
            ))}
          </TBody>
        </Table>
      )}
    </>
  );
}
