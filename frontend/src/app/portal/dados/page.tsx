import type { Metadata } from "next";
import Link from "next/link";

import { PageHeader } from "@/components/layout/page-header";
import { ContactsEditor, EmergencyContactsEditor } from "@/components/people/contacts";
import { AddressCard, IdentityCard } from "@/components/portal/my-data";
import { InlineAlert } from "@/components/ui/inline-alert";
import { PORTAL_DATA, type MyData, type MyDataPerson } from "@/lib/my-data";
import { param, type SearchParams } from "@/lib/server/params";
import { getTenantAccess, loadOrRedirect, requireModule } from "@/lib/server/session";
import { cn } from "@/lib/utils";

export const metadata: Metadata = { title: "Meus dados" };

/** Dados da própria pessoa e dos alunos menores de quem é responsável legal (T-406, HU-POR-003). */
export default async function PortalMyDataPage({
  searchParams,
}: {
  searchParams: Promise<SearchParams>;
}) {
  const [access, params] = await Promise.all([getTenantAccess(), searchParams]);
  requireModule(access, "portal");
  const people = await loadOrRedirect<MyDataPerson[]>("people/portal/");
  const wanted = param(params, "pessoa", 36);
  const chosen = people.find((p) => p.person_id === wanted) ?? people[0];
  const data = chosen ? await loadOrRedirect<MyData>(`people/portal/${chosen.person_id}/`) : null;

  return (
    <>
      <PageHeader
        title="Meus dados"
        description="O que a escola usa para falar com você e emitir documentos."
        breadcrumbs={[{ label: "Mais", href: "/portal/mais" }, { label: "Meus dados" }]}
      />
      {data ? (
        <div className="flex flex-col gap-4">
          {people.length > 1 ? (
            <nav aria-label="De quem são os dados" className="flex flex-wrap gap-2">
              {people.map((p) => (
                <Link
                  key={p.person_id}
                  href={`${PORTAL_DATA}?pessoa=${p.person_id}`}
                  aria-current={p.person_id === data.person_id ? "page" : undefined}
                  className={cn(
                    "state-layer border-outline flex min-h-11 items-center rounded-sm border px-4 text-sm font-medium",
                    p.person_id === data.person_id
                      ? "bg-secondary-container text-on-secondary-container border-transparent"
                      : "bg-surface hover:bg-surface-muted",
                  )}
                >
                  {p.is_self ? `${p.name} (você)` : p.name}
                </Link>
              ))}
            </nav>
          ) : null}
          {/* A chave troca os formulários junto com a pessoa. */}
          <div key={data.person_id} className="flex flex-col gap-4">
            <IdentityCard data={data} />
            <ContactsEditor
              person={{ id: data.person_id, contacts: withIds(data.contacts) }}
              path={`people/portal/${data.person_id}/contacts`}
              canEdit
              asCard
            />
            <AddressCard
              data={data}
              others={people.filter((p) => p.person_id !== data.person_id)}
            />
            {data.is_student ? (
              <EmergencyContactsEditor
                person={{
                  id: data.person_id,
                  emergency_contacts: withIds(data.emergency_contacts).map((c, i) => ({
                    ...c,
                    priority: i + 1,
                  })),
                }}
                path={`people/portal/${data.person_id}/emergency-contacts`}
                canEdit
                asCard
              />
            ) : null}
          </div>
        </div>
      ) : (
        <InlineAlert tone="info" title="Peça ao seu responsável">
          Enquanto você é menor de idade, quem atualiza os seus dados é o seu responsável legal, no
          portal ou na secretaria.
        </InlineAlert>
      )}
    </>
  );
}

/** O editor é o mesmo da ficha da pessoa, que identifica as linhas; aqui basta a posição. */
function withIds<T>(rows: readonly T[]): (T & { id: string })[] {
  return rows.map((row, i) => ({ ...row, id: String(i) }));
}
