"use client";

import { FileUp, Search, Send } from "lucide-react";
import { useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { StatusBadge } from "@/components/ui/status-badge";
import type { components } from "@/lib/api/schema";
import { bff, type BffError, type BffResult } from "@/lib/client/bff";
import { HOLDER_SHORT, preEnrollmentStatus, RELATIONSHIPS } from "@/lib/enrollment";
import { formatDateTime } from "@/lib/format";
import { ACCEPTED_FILES, MAX_UPLOAD_MB, uploadForm } from "@/lib/people";

type S = components["schemas"];
type Tracked = S["PreEnrollmentPublic"];
type Access = { protocol: string; access_code: string };

const PATH = "enrollment/public/pre-enrollments";

/** Pré-matrícula sem login (HU-MAT-001): dados, documentos e envio, ou acompanhamento pelo protocolo. */
export function PreEnrollmentPortal({ units }: { units: S["OfferUnit"][] }) {
  const [mode, setMode] = useState<"new" | "track">(units.length > 0 ? "new" : "track");
  const [access, setAccess] = useState<Access | null>(null);
  const [item, setItem] = useState<Tracked | null>(null);
  const [isNew, setIsNew] = useState(false);

  if (item && access) {
    return <Tracking item={item} access={access} showCode={isNew} onChange={setItem} />;
  }
  return (
    <div className="flex flex-col gap-6">
      {units.length > 0 ? (
        <div className="flex flex-wrap gap-2" role="group" aria-label="O que você quer fazer?">
          <Button
            variant={mode === "new" ? "primary" : "secondary"}
            aria-pressed={mode === "new"}
            onClick={() => setMode("new")}
          >
            Nova pré-matrícula
          </Button>
          <Button
            variant={mode === "track" ? "primary" : "secondary"}
            aria-pressed={mode === "track"}
            onClick={() => setMode("track")}
          >
            Continuar ou acompanhar
          </Button>
        </div>
      ) : (
        <InlineAlert tone="info" title="Pré-matrículas fechadas">
          Nenhuma série está recebendo pré-matrículas agora. Se você já enviou a sua, acompanhe
          abaixo.
        </InlineAlert>
      )}
      {mode === "new" ? (
        <StartForm
          units={units}
          onCreated={(created) => {
            setAccess({ protocol: created.protocol, access_code: created.access_code });
            setIsNew(true);
            setItem(created);
          }}
        />
      ) : (
        <LookupForm
          onFound={(found, used) => {
            setAccess(used);
            setIsNew(false);
            setItem(found);
          }}
        />
      )}
    </div>
  );
}

/** Mutação sem sessão: não redireciona ao login. */
function usePublicAction() {
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<BffError | null>(null);
  async function run<T>(call: () => Promise<BffResult<T>>): Promise<T | null> {
    setPending(true);
    setError(null);
    const result = await call();
    setPending(false);
    if (result.ok) return result.data;
    setError(result.error);
    return null;
  }
  return { run, pending, error };
}

function ErrorAlert({ error }: { error: BffError | null }) {
  if (!error) return null;
  return (
    <InlineAlert tone="danger" title="Não foi possível continuar">
      {error.status === 429
        ? "Muitas tentativas em pouco tempo. Aguarde um minuto e tente de novo."
        : error.detail}
    </InlineAlert>
  );
}

function StartForm({
  units,
  onCreated,
}: {
  units: S["OfferUnit"][];
  onCreated: (created: S["PreEnrollmentCreated"]) => void;
}) {
  const { run, pending, error } = usePublicAction();
  const [unitId, setUnitId] = useState(units[0]?.id ?? "");
  const unit = units.find((u) => u.id === unitId) ?? units[0];
  const [periodId, setPeriodId] = useState(unit?.periods[0]?.id ?? "");
  const period = unit?.periods.find((p) => p.id === periodId) ?? unit?.periods[0];
  const [levelId, setLevelId] = useState("");
  const level = period?.levels.find((l) => l.id === levelId);
  const [accepted, setAccepted] = useState(false);
  const err = (name: string) => {
    const message = error?.fieldErrors[name];
    return message ? { error: message } : {};
  };

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = Object.fromEntries(new FormData(event.currentTarget)) as Record<string, string>;
    const created = await run(() =>
      bff<S["PreEnrollmentCreated"]>("POST", PATH, {
        ...data,
        unit_id: unit?.id,
        academic_period_id: period?.id,
        level_id: levelId,
      }),
    );
    if (created) onCreated(created);
  }

  return (
    <form onSubmit={submit} noValidate className="flex flex-col gap-6">
      <ErrorAlert error={error} />
      <fieldset className="grid gap-4 sm:grid-cols-2">
        <legend className="mb-2 font-semibold">1. Vaga pretendida</legend>
        <Field id="pre-unit" label="Unidade">
          {(c) => (
            <Select
              {...c}
              value={unit?.id}
              onChange={(e) => {
                setUnitId(e.target.value);
                setPeriodId("");
                setLevelId("");
              }}
            >
              {units.map((u) => (
                <option key={u.id} value={u.id}>
                  {u.name}
                </option>
              ))}
            </Select>
          )}
        </Field>
        <Field id="pre-period" label="Período letivo">
          {(c) => (
            <Select
              {...c}
              value={period?.id}
              onChange={(e) => {
                setPeriodId(e.target.value);
                setLevelId("");
              }}
            >
              {(unit?.periods ?? []).map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </Select>
          )}
        </Field>
        <Field id="pre-level" label="Série" {...err("level_id")}>
          {(c) => (
            <Select {...c} value={levelId} onChange={(e) => setLevelId(e.target.value)}>
              <option value="">Selecione</option>
              {(period?.levels ?? []).map((l) => (
                <option key={l.id} value={l.id}>
                  {l.name} · {l.program_name}
                </option>
              ))}
            </Select>
          )}
        </Field>
        <Field id="pre-shift" label="Turno de preferência" optional {...err("preferred_shift")}>
          {(c) => (
            <Select key={levelId} {...c} name="preferred_shift" defaultValue="">
              <option value="">Sem preferência</option>
              {(level?.shifts ?? []).map((s) => (
                <option key={s.value} value={s.value}>
                  {s.label}
                </option>
              ))}
            </Select>
          )}
        </Field>
      </fieldset>
      <fieldset className="grid gap-4 sm:grid-cols-2">
        <legend className="mb-2 font-semibold">2. Aluno</legend>
        <Field id="pre-student" label="Nome completo do aluno" {...err("student_name")}>
          {(c) => <Input {...c} name="student_name" maxLength={200} autoComplete="off" />}
        </Field>
        <Field id="pre-birth" label="Data de nascimento" {...err("student_birth_date")}>
          {(c) => <Input {...c} name="student_birth_date" type="date" />}
        </Field>
        <Field id="pre-student-cpf" label="CPF do aluno" optional {...err("student_cpf")}>
          {(c) => (
            <Input
              {...c}
              name="student_cpf"
              inputMode="numeric"
              maxLength={14}
              autoComplete="off"
            />
          )}
        </Field>
      </fieldset>
      <fieldset className="grid gap-4 sm:grid-cols-2">
        <legend className="mb-2 font-semibold">3. Responsável</legend>
        <Field id="pre-guardian" label="Seu nome completo" {...err("guardian_name")}>
          {(c) => <Input {...c} name="guardian_name" maxLength={200} autoComplete="name" />}
        </Field>
        <Field id="pre-relationship" label="Parentesco" {...err("relationship")}>
          {(c) => (
            <Select {...c} name="relationship" defaultValue="mother">
              {Object.entries(RELATIONSHIPS).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </Select>
          )}
        </Field>
        <Field id="pre-guardian-cpf" label="Seu CPF" {...err("guardian_cpf")}>
          {(c) => (
            <Input
              {...c}
              name="guardian_cpf"
              inputMode="numeric"
              maxLength={14}
              autoComplete="off"
            />
          )}
        </Field>
        <Field id="pre-phone" label="Celular com DDD" {...err("guardian_phone")}>
          {(c) => (
            <Input {...c} name="guardian_phone" type="tel" maxLength={20} autoComplete="tel" />
          )}
        </Field>
        <Field id="pre-email" label="E-mail" {...err("guardian_email")}>
          {(c) => (
            <Input {...c} name="guardian_email" type="email" maxLength={254} autoComplete="email" />
          )}
        </Field>
      </fieldset>
      <label className="flex items-start gap-2 text-sm">
        <input
          type="checkbox"
          className="mt-1"
          checked={accepted}
          onChange={(e) => setAccepted(e.target.checked)}
        />
        <span>
          Declaro que sou responsável pelo aluno e que os dados são verdadeiros. Eles serão usados
          pela escola somente para analisar esta pré-matrícula.
        </span>
      </label>
      <div>
        <Button type="submit" loading={pending} disabled={!accepted || !levelId}>
          Continuar
        </Button>
        <p className="text-text-muted mt-2 text-sm">
          A pré-matrícula não garante a vaga. A secretaria analisa e entra em contato.
        </p>
      </div>
    </form>
  );
}

function LookupForm({ onFound }: { onFound: (item: Tracked, access: Access) => void }) {
  const { run, pending, error } = usePublicAction();
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const access = {
      protocol: String(form.get("protocol") ?? "").trim(),
      access_code: String(form.get("access_code") ?? "").trim(),
    };
    const found = await run(() => bff<Tracked>("POST", `${PATH}/lookup`, access));
    if (found) onFound(found, access);
  }
  return (
    <form onSubmit={submit} noValidate className="flex flex-col gap-4 sm:max-w-sm">
      <ErrorAlert error={error} />
      <Field id="pre-protocol" label="Protocolo">
        {(c) => <Input {...c} name="protocol" maxLength={12} autoComplete="off" />}
      </Field>
      <Field id="pre-code" label="Código de acesso">
        {(c) => <Input {...c} name="access_code" maxLength={20} autoComplete="off" />}
      </Field>
      <div>
        <Button type="submit" loading={pending}>
          <Search aria-hidden="true" />
          Consultar
        </Button>
      </div>
    </form>
  );
}

function Tracking({
  item,
  access,
  showCode,
  onChange,
}: {
  item: Tracked;
  access: Access;
  showCode: boolean;
  onChange: (item: Tracked) => void;
}) {
  const { run, pending, error } = usePublicAction();
  const st = preEnrollmentStatus(item.status);
  const missing = item.documents.some((d) => !d.is_sent);

  async function send(document: Tracked["documents"][number], file: File) {
    const form = new FormData();
    form.set("protocol", access.protocol);
    form.set("access_code", access.access_code);
    form.set("kind", document.kind);
    form.set("holder", document.holder);
    form.set("file", file);
    const updated = await run(() => uploadForm<Tracked>("POST", `${PATH}/documents`, form));
    if (updated) onChange(updated);
  }

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center gap-2">
        <h2 className="text-lg font-semibold">
          {item.student_first_name} · {item.level_name}
        </h2>
        <StatusBadge tone={st.tone}>{st.label}</StatusBadge>
      </div>
      {showCode ? (
        <InlineAlert tone="warning" title="Anote o protocolo e o código de acesso">
          <dl className="flex flex-col gap-1">
            <div>
              <dt className="inline">Protocolo: </dt>
              <dd className="inline font-mono font-semibold">{access.protocol}</dd>
            </div>
            <div>
              <dt className="inline">Código de acesso: </dt>
              <dd className="inline font-mono font-semibold">{access.access_code}</dd>
            </div>
          </dl>
          Você precisa dos dois para continuar depois ou acompanhar a análise. O código não será
          mostrado de novo.
        </InlineAlert>
      ) : (
        <p className="text-text-muted text-sm">Protocolo {item.protocol}</p>
      )}
      <ErrorAlert error={error} />
      {item.status === "draft" ? (
        <>
          {item.documents.length > 0 ? (
            <>
              <p className="text-sm">
                Envie os documentos abaixo em PDF, JPEG, PNG ou WebP, com até {MAX_UPLOAD_MB} MB
                cada.
              </p>
              <ul
                aria-label="Documentos obrigatórios"
                className="divide-border flex flex-col divide-y"
              >
                {item.documents.map((d) => {
                  const id = `pre-doc-${d.kind}-${d.holder}`;
                  return (
                    <li
                      key={id}
                      className="flex flex-wrap items-center justify-between gap-2 py-3 text-sm"
                    >
                      <label htmlFor={id} className="font-medium">
                        {d.kind_label} ({HOLDER_SHORT[d.holder]})
                      </label>
                      <StatusBadge tone={d.is_sent ? "success" : "warning"}>
                        {d.is_sent ? "Enviado" : "Falta enviar"}
                      </StatusBadge>
                      <input
                        id={id}
                        type="file"
                        accept={ACCEPTED_FILES}
                        disabled={pending}
                        className="file:bg-secondary-container file:text-on-secondary-container w-full text-sm file:mr-3 file:rounded-full file:border-0 file:px-4 file:py-2"
                        onChange={(e) => {
                          const file = e.currentTarget.files?.[0];
                          if (file) void send(d, file);
                          e.currentTarget.value = "";
                        }}
                      />
                    </li>
                  );
                })}
              </ul>
            </>
          ) : null}
          <div>
            <Button
              loading={pending}
              disabled={missing}
              onClick={async () => {
                const sent = await run(() => bff<Tracked>("POST", `${PATH}/submit`, access));
                if (sent) onChange(sent);
              }}
            >
              {missing ? <FileUp aria-hidden="true" /> : <Send aria-hidden="true" />}
              Enviar para análise
            </Button>
            {missing ? (
              <p className="text-text-muted mt-2 text-sm">Falta enviar documento obrigatório.</p>
            ) : null}
          </div>
        </>
      ) : (
        <InlineAlert
          tone={item.status === "rejected" ? "warning" : "success"}
          title={
            item.status === "submitted"
              ? "Pré-matrícula enviada"
              : item.status === "converted"
                ? "Pré-matrícula aceita"
                : "Pré-matrícula não aceita"
          }
        >
          {item.status === "submitted"
            ? `Enviada em ${formatDateTime(item.submitted_at)}. A secretaria vai analisar e entrar em contato.`
            : item.status === "converted"
              ? "A matrícula foi registrada. A secretaria informa os próximos passos."
              : "Fale com a secretaria para saber o motivo."}
        </InlineAlert>
      )}
    </div>
  );
}
