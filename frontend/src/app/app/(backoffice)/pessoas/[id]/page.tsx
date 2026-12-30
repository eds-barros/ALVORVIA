import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import { PageHeader } from "@/components/layout/page-header";
import {
  AddressesEditor,
  ContactsEditor,
  EmergencyContactsEditor,
} from "@/components/people/contacts";
import { DocumentsPanel } from "@/components/people/documents-panel";
import { HealthPanel } from "@/components/people/health-panel";
import { PersonForm } from "@/components/people/person-form";
import { AnonymizePerson, PersonPhoto } from "@/components/people/person-extras";
import { StaffForm, TeacherForm } from "@/components/people/roles-panel";
import { StudentPanel } from "@/components/people/student-panel";
import { StatusBadge } from "@/components/ui/status-badge";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import type { components } from "@/lib/api/schema";
import { formatDate } from "@/lib/format";
import { ageOn, ROLE_LABELS } from "@/lib/people";
import { serverApiGet } from "@/lib/server/api";
import { isUuid, param, type SearchParams } from "@/lib/server/params";
import { getTenantAccess, loadOrRedirect, requirePermission } from "@/lib/server/session";

export const metadata: Metadata = { title: "Pessoa" };

type S = components["schemas"];

async function optional<T>(path: string, fallback: T): Promise<T> {
  const result = await serverApiGet<T>(path);
  return result.ok ? result.data : fallback;
}

/** Ficha da pessoa, com uma aba por assunto e papéis acumulados (RN-CAD-008). */
export default async function PersonPage({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>;
  searchParams: Promise<SearchParams>;
}) {
  const [{ id }, query, access] = await Promise.all([params, searchParams, getTenantAccess()]);
  requirePermission(access, "people.person.view");
  if (!isUuid(id)) notFound();
  const can = (code: string) => access.permissions.includes(code);
  const canManage = can("people.person.manage");
  const canHealth = can("people.health.view");
  const canHealthManage = can("people.health.manage");
  const canDocuments = can("people.identity.view") || canHealth;
  // Endereços usados pelas telas de documentos pendentes e de contrato.
  const wanted = param(query, "aba", 20);
  const tab = wanted === "contatos" || (wanted === "documentos" && canDocuments) ? wanted : "dados";

  const person = await loadOrRedirect<S["PersonDetail"]>(`people/${id}/`);
  const student = person.student;
  const [units, documents, studentDetail, guardians, pickups, accommodations, teacher, staff] =
    await Promise.all([
      optional<S["UnitOption"][]>("institution/units/options/", []),
      canDocuments
        ? optional<S["PersonDocument"][]>(`people/${id}/documents/`, [])
        : Promise.resolve([]),
      student
        ? optional<S["Student"] | null>(`people/students/${student.id}/`, null)
        : Promise.resolve(null),
      student
        ? optional<S["Guardianship"][]>(`people/students/${student.id}/guardians/`, [])
        : Promise.resolve([]),
      student
        ? optional<S["Pickup"][]>(`people/students/${student.id}/pickups/`, [])
        : Promise.resolve([]),
      student && can("people.accommodation.view")
        ? optional<S["Accommodation"][] | null>(
            `people/students/${student.id}/accommodations/`,
            null,
          )
        : Promise.resolve(null),
      person.teacher_id
        ? optional<S["Teacher"] | null>(`people/teachers/${person.teacher_id}/`, null)
        : Promise.resolve(null),
      person.staff_id
        ? optional<S["Staff"] | null>(`people/staff/${person.staff_id}/`, null)
        : Promise.resolve(null),
    ]);

  const subtitle = [
    person.birth_date
      ? `${formatDate(person.birth_date)} (${ageOn(person.birth_date)} anos)`
      : "Sem data de nascimento",
    studentDetail ? `RA ${studentDetail.registration_number}` : null,
  ]
    .filter(Boolean)
    .join(" · ");

  return (
    <>
      <PageHeader
        title={person.display_name}
        description={subtitle}
        breadcrumbs={[{ label: "Pessoas", href: "/app/pessoas" }, { label: person.display_name }]}
      />
      <div className="mb-4 flex flex-wrap items-center gap-4">
        <PersonPhoto
          personId={person.id}
          hasPhoto={person.has_photo}
          name={person.display_name}
          canEdit={canManage}
        />
        <div className="flex flex-wrap gap-2">
          {person.roles.length === 0 ? <StatusBadge tone="neutral">Sem papel</StatusBadge> : null}
          {person.roles.map((r) => (
            <StatusBadge key={r} tone="info">
              {ROLE_LABELS[r] ?? r}
            </StatusBadge>
          ))}
          {person.is_minor && person.birth_date ? (
            <StatusBadge tone="warning">Menor de idade</StatusBadge>
          ) : null}
        </div>
        {student && access.modules.includes("academic") && can("academic.result.manage") ? (
          <Link
            href={`/app/academico/historico/${student.id}`}
            className="text-link text-sm font-medium underline-offset-2 hover:underline sm:ml-auto"
          >
            Histórico escolar
          </Link>
        ) : null}
      </div>

      <Tabs defaultValue={tab}>
        <TabsList aria-label="Seções da ficha" className="flex-wrap overflow-visible">
          <TabsTrigger value="dados">Dados pessoais</TabsTrigger>
          <TabsTrigger value="contatos">Contatos e endereços</TabsTrigger>
          <TabsTrigger value="aluno">Aluno</TabsTrigger>
          {canHealth ? <TabsTrigger value="saude">Saúde</TabsTrigger> : null}
          <TabsTrigger value="profissional">Professor e funcionário</TabsTrigger>
          {canDocuments ? <TabsTrigger value="documentos">Documentos</TabsTrigger> : null}
          {can("people.person.anonymize") ? (
            <TabsTrigger value="privacidade">Privacidade</TabsTrigger>
          ) : null}
        </TabsList>

        <TabsContent value="dados">
          <PersonForm initial={person} canEditIdentity={can("people.identity.view") && canManage} />
        </TabsContent>

        <TabsContent value="contatos" className="flex flex-col gap-4">
          <ContactsEditor person={person} canEdit={canManage} />
          <AddressesEditor person={person} canEdit={canManage} />
          <EmergencyContactsEditor person={person} canEdit={canManage} />
        </TabsContent>

        <TabsContent value="aluno">
          <StudentPanel
            personId={person.id}
            isMinor={person.is_minor}
            student={studentDetail}
            guardians={guardians}
            pickups={pickups}
            accommodations={accommodations}
            units={units}
            canManage={canManage}
            canManageAccommodations={canHealthManage}
          />
        </TabsContent>

        {canHealth ? (
          <TabsContent value="saude">
            <HealthPanel personId={person.id} canManage={canHealthManage} />
          </TabsContent>
        ) : null}

        <TabsContent value="profissional" className="flex flex-col gap-6">
          <section className="border-border bg-surface flex flex-col gap-3 rounded-md border p-4">
            <h3 className="text-sm font-semibold">Professor</h3>
            <TeacherForm personId={person.id} teacher={teacher} canManage={canManage} />
          </section>
          <section className="border-border bg-surface flex flex-col gap-3 rounded-md border p-4">
            <h3 className="text-sm font-semibold">Funcionário</h3>
            <StaffForm personId={person.id} staff={staff} units={units} canManage={canManage} />
          </section>
        </TabsContent>

        {canDocuments ? (
          <TabsContent value="documentos">
            <DocumentsPanel
              personId={person.id}
              documents={documents}
              canUpload={canManage && can("people.identity.view")}
              canReview={canManage && can("people.identity.view")}
              canUploadMedical={canHealthManage}
              canReadMedicalWithoutReason={canHealthManage}
            />
          </TabsContent>
        ) : null}

        {can("people.person.anonymize") ? (
          <TabsContent value="privacidade">
            <AnonymizePerson personId={person.id} name={person.display_name} />
          </TabsContent>
        ) : null}
      </Tabs>
    </>
  );
}
