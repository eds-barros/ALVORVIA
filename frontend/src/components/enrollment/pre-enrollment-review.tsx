"use client";

import { CheckCircle2, Download } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import type { components } from "@/lib/api/schema";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";
import { HOLDER_SHORT, occupancyLabel } from "@/lib/enrollment";
import { browserDownloadUrl } from "@/lib/people";
import { queryString } from "@/lib/server/params";

type S = components["schemas"];
type Detail = S["PreEnrollmentDetail"];
type ClassGroup = S["ClassGroupOccupancy"];

/** Arquivos enviados pelo responsável, abertos por link temporário. */
export function PreEnrollmentDocuments({
  id,
  documents,
}: {
  id: string;
  documents: Detail["documents"];
}) {
  const { run, pending, error } = useAction();
  if (documents.length === 0) {
    return <p className="text-text-muted text-sm">Nenhum documento anexado.</p>;
  }
  return (
    <div className="flex flex-col gap-3">
      {error ? (
        <InlineAlert tone="danger" title="Não foi possível abrir">
          {error.detail}
        </InlineAlert>
      ) : null}
      <ul aria-label="Documentos enviados" className="divide-border flex flex-col divide-y">
        {documents.map((d) => (
          <li key={d.id} className="flex flex-wrap items-center justify-between gap-2 py-2 text-sm">
            <span>
              {d.kind_label} ({HOLDER_SHORT[d.holder]})
            </span>
            <Button
              variant="secondary"
              disabled={pending}
              aria-label={`Abrir ${d.kind_label} (${HOLDER_SHORT[d.holder]})`}
              onClick={async () => {
                const result = await run<S["ContractDownload"]>(
                  () => bff("POST", `enrollment/pre-enrollments/${id}/documents/${d.id}/download`),
                  { refresh: false },
                );
                if (result.ok)
                  window.open(browserDownloadUrl(result.data.url), "_blank", "noopener");
              }}
            >
              <Download aria-hidden="true" />
              Abrir
            </Button>
          </li>
        ))}
      </ul>
    </div>
  );
}

/** Análise da Secretaria: converter em matrícula pendente ou recusar (HU-MAT-001). */
export function PreEnrollmentReview({ item, canOverride }: { item: Detail; canOverride: boolean }) {
  const router = useRouter();
  const { run, pending, error, setError } = useAction();
  const [groups, setGroups] = useState<ClassGroup[] | null>(null);
  const [groupId, setGroupId] = useState("");
  const [overReason, setOverReason] = useState("");
  const byCpf = item.student_matches.find((m) => m.by_cpf);
  const [personId, setPersonId] = useState(byCpf?.person_id ?? "");
  const [legal, setLegal] = useState(item.relationship === "legal_guardian");
  const [checked, setChecked] = useState(false);
  const [rejecting, setRejecting] = useState(false);
  const [reason, setReason] = useState("");
  const hasMatches = item.student_matches.length > 0 || item.guardian_matches.length > 0;

  useEffect(() => {
    let alive = true;
    void bff<ClassGroup[]>(
      "GET",
      `enrollment/class-groups/${queryString({ unit_id: item.unit_id, academic_period_id: item.academic_period_id })}`,
    ).then((result) => {
      if (alive) setGroups(result.ok ? result.data : []);
    });
    return () => {
      alive = false;
    };
  }, [item.unit_id, item.academic_period_id]);

  const group = groups?.find((g) => g.id === groupId);
  const full = group?.available === 0;

  async function convert() {
    const result = await run<Detail>(
      () =>
        bff("POST", `enrollment/pre-enrollments/${item.id}/convert`, {
          class_group_id: groupId,
          is_legal_guardian: legal,
          confirm_matches: checked,
          student_person_id: personId || null,
          over_capacity_reason: full ? overReason : "",
        }),
      { refresh: false },
    );
    if (result.ok) router.push(`/app/matriculas/${result.data.enrollment_id}`);
  }

  return (
    <div className="flex flex-col gap-4">
      {error && !rejecting ? (
        <InlineAlert tone="danger" title="Não foi possível concluir">
          {error.detail}
        </InlineAlert>
      ) : null}
      {hasMatches ? (
        <InlineAlert tone="warning" title="Já há cadastros parecidos">
          <div className="flex flex-col gap-3">
            {item.guardian_matches.map((m) => (
              <p key={m.person_id}>
                O CPF do responsável já pertence a <strong>{m.name}</strong>. Esse cadastro será
                usado, sem alterar os dados dele.
              </p>
            ))}
            {item.student_matches.length > 0 ? (
              <label className="flex flex-col gap-1 sm:max-w-md">
                <span className="font-medium">Cadastro do aluno</span>
                <Select value={personId} onChange={(e) => setPersonId(e.target.value)}>
                  {byCpf ? null : <option value="">Criar um cadastro novo</option>}
                  {(byCpf ? [byCpf] : item.student_matches).map((m) => (
                    <option key={m.person_id} value={m.person_id}>
                      Usar {m.name}
                      {m.registration_number ? ` (RA ${m.registration_number})` : ""}
                      {m.by_cpf ? ", mesmo CPF" : ", mesmo nome e nascimento"}
                    </option>
                  ))}
                </Select>
              </label>
            ) : null}
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={checked}
                onChange={(e) => setChecked(e.target.checked)}
              />
              Conferi que são as mesmas pessoas indicadas acima
            </label>
          </div>
        </InlineAlert>
      ) : null}
      <Field
        id="convert-group"
        label="Turma"
        hint="A vaga é reservada ao converter."
        className="sm:max-w-md"
      >
        {(c) => (
          <Select
            {...c}
            value={groupId}
            disabled={groups === null}
            onChange={(e) => setGroupId(e.target.value)}
          >
            <option value="">{groups === null ? "Carregando turmas…" : "Selecione"}</option>
            {(groups ?? []).map((g) => (
              <option key={g.id} value={g.id}>
                {g.name} · {g.level_name} · {occupancyLabel(g).label}
              </option>
            ))}
          </Select>
        )}
      </Field>
      {full ? (
        canOverride ? (
          <Field
            id="convert-over"
            label="Justificativa da vaga excedente"
            hint="A turma está lotada (RN-MAT-001)."
            className="sm:max-w-md"
          >
            {(c) => (
              <Input
                {...c}
                value={overReason}
                maxLength={1000}
                onChange={(e) => setOverReason(e.target.value)}
              />
            )}
          </Field>
        ) : (
          <InlineAlert tone="warning" title="Turma lotada">
            Escolha outra turma ou peça à Direção.
          </InlineAlert>
        )
      ) : null}
      <label className="flex items-center gap-2 text-sm">
        <input type="checkbox" checked={legal} onChange={(e) => setLegal(e.target.checked)} />
        {item.guardian_name} é responsável legal pelo aluno
      </label>
      <p className="text-text-muted text-sm">
        Aluno menor de idade só pode ser matriculado com um responsável legal no cadastro.
      </p>
      <div className="flex flex-wrap gap-2">
        <Button
          loading={pending && !rejecting}
          disabled={
            !groupId || (hasMatches && !checked) || (full && (!canOverride || !overReason.trim()))
          }
          onClick={() => void convert()}
        >
          <CheckCircle2 aria-hidden="true" />
          Converter em matrícula
        </Button>
        <Button
          variant="secondary"
          disabled={pending}
          onClick={() => {
            setError(null);
            setReason("");
            setRejecting(true);
          }}
        >
          Recusar
        </Button>
      </div>
      <ConfirmDialog
        open={rejecting}
        onOpenChange={(open) => {
          setRejecting(open);
          setError(null);
        }}
        title="Recusar pré-matrícula?"
        consequence={
          error
            ? error.detail
            : "O responsável verá que ela não foi aceita. O motivo fica só para a escola."
        }
        confirmLabel="Recusar"
        destructive
        loading={pending}
        confirmDisabled={reason.trim().length < 5}
        onConfirm={async () => {
          const result = await run(() =>
            bff("POST", `enrollment/pre-enrollments/${item.id}/reject`, { reason }),
          );
          if (result.ok) setRejecting(false);
        }}
      >
        <label className="mt-3 flex flex-col gap-1 text-sm">
          <span className="font-medium">Motivo</span>
          <Input value={reason} maxLength={1000} onChange={(e) => setReason(e.target.value)} />
        </label>
      </ConfirmDialog>
    </div>
  );
}
