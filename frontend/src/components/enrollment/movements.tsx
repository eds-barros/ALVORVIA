"use client";

import { ArrowRightLeft, FileText, Undo2 } from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { StatusBadge } from "@/components/ui/status-badge";
import type { components } from "@/lib/api/schema";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";
import { MOVEMENT_KINDS, movementKind, movementRoute, movementStatus } from "@/lib/enrollment";
import { formatDate, todayIso } from "@/lib/format";
import { browserDownloadUrl } from "@/lib/people";

type S = components["schemas"];
type Movement = S["Movement"];
type Option = S["TransferOption"];

const EFFECT: Record<string, string> = {
  internal_transfer:
    "O aluno sai das turmas-disciplina atuais e entra nas da turma escolhida. A vaga atual é liberada.",
  external_transfer:
    "A matrícula é encerrada como transferida e a vaga é liberada. A declaração fica disponível depois da efetivação.",
  lock: "O aluno sai das turmas-disciplina e deixa de constar como ativo. A vaga continua reservada.",
  return: "O aluno volta a ficar ativo na mesma turma.",
  cancel: "A matrícula é encerrada e a vaga é liberada. Para voltar, será preciso outra matrícula.",
};
const ENTERS = ["internal_transfer", "return"];

/** Registra transferência, trancamento, reingresso ou cancelamento (HU-MAT-005, T-125). */
export function MovementDialog({
  enrollmentId,
  allowed,
  others,
  canOverride,
}: {
  enrollmentId: string;
  allowed: string[];
  /** Períodos com outra matrícula vigente do aluno. */
  others: string[];
  canOverride: boolean;
}) {
  const { run, pending, error, setError } = useAction();
  const [open, setOpen] = useState(false);
  const [kind, setKind] = useState("");
  const [groupId, setGroupId] = useState("");
  const [options, setOptions] = useState<Option[] | null>(null);
  const [loadError, setLoadError] = useState("");
  const today = todayIso();
  const [date, setDate] = useState(today);
  const isTransfer = kind === "internal_transfer";
  const leaves = kind === "cancel" || kind === "external_transfer";
  const target = options?.find((o) => o.id === groupId);
  const isFull = isTransfer && target?.available === 0;
  const err = (name: string) => {
    const message = error?.fieldErrors[name];
    return message ? { error: message } : {};
  };

  useEffect(() => {
    if (!open || !isTransfer || options) return;
    let alive = true;
    void bff<Option[]>("GET", `enrollment/enrollments/${enrollmentId}/transfer-options`).then(
      (result) => {
        if (!alive) return;
        if (result.ok) setOptions(result.data);
        else setLoadError(result.error.detail);
      },
    );
    return () => {
      alive = false;
    };
  }, [open, isTransfer, options, enrollmentId]);

  function toggle(value: boolean) {
    setOpen(value);
    setError(null);
    setLoadError("");
    if (value) {
      setKind("");
      setGroupId("");
      setOptions(null);
      setDate(today);
    }
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const text = (name: string) => String(form.get(name) ?? "").trim();
    const result = await run(() =>
      bff("POST", `enrollment/enrollments/${enrollmentId}/movements`, {
        kind,
        effective_date: date,
        reason: text("reason"),
        class_group_id: isTransfer ? groupId || null : null,
        destination_school: text("destination_school"),
        over_capacity_reason: text("over_capacity_reason"),
      }),
    );
    if (result.ok) setOpen(false);
  }

  return (
    <Dialog open={open} onOpenChange={toggle}>
      <Button variant="secondary" onClick={() => toggle(true)}>
        <ArrowRightLeft aria-hidden="true" />
        Registrar movimentação
      </Button>
      <DialogContent className="max-h-[calc(100dvh-2rem)] overflow-y-auto">
        <DialogTitle>Registrar movimentação</DialogTitle>
        <DialogDescription>
          {kind ? EFFECT[kind] : "Escolha o tipo para ver o que muda na matrícula."}
        </DialogDescription>
        <form onSubmit={submit} noValidate className="flex flex-col gap-4">
          {error || loadError ? (
            <InlineAlert tone="danger" title="Não foi possível continuar">
              {error?.detail ?? loadError}
            </InlineAlert>
          ) : null}
          <Field id="movement-kind" label="Tipo">
            {(c) => (
              <Select
                {...c}
                value={kind}
                onChange={(e) => {
                  setKind(e.target.value);
                  setError(null);
                  if (ENTERS.includes(e.target.value) && date > today) setDate(today);
                }}
              >
                <option value="">Selecione</option>
                {Object.keys(MOVEMENT_KINDS)
                  .filter((k) => allowed.includes(k))
                  .map((k) => (
                    <option key={k} value={k}>
                      {movementKind(k)}
                    </option>
                  ))}
              </Select>
            )}
          </Field>
          {isTransfer ? (
            options?.length === 0 ? (
              <InlineAlert tone="info" title="Nenhuma turma de destino">
                Não há outra turma aberta da mesma série nas unidades do seu perfil.
              </InlineAlert>
            ) : (
              <Field id="movement-group" label="Turma de destino" {...err("class_group_id")}>
                {(c) => (
                  <Select {...c} value={groupId} onChange={(e) => setGroupId(e.target.value)}>
                    <option value="">{options ? "Selecione" : "Carregando…"}</option>
                    {(options ?? []).map((o) => (
                      <option key={o.id} value={o.id}>
                        {`${o.name} · ${o.shift_label} · ${o.unit_name} · ${
                          o.available === 0 ? "lotada" : `${o.available} vaga(s)`
                        }`}
                      </option>
                    ))}
                  </Select>
                )}
              </Field>
            )
          ) : null}
          {isFull ? (
            canOverride ? (
              <Field
                id="movement-over"
                label="Justificativa da vaga excedente"
                {...err("over_capacity_reason")}
              >
                {(c) => <Input {...c} name="over_capacity_reason" maxLength={1000} />}
              </Field>
            ) : (
              <InlineAlert tone="warning" title="Turma lotada">
                Só a Direção pode transferir para uma turma sem vagas.
              </InlineAlert>
            )
          ) : null}
          {kind === "external_transfer" ? (
            <Field
              id="movement-school"
              label="Escola de destino"
              optional
              {...err("destination_school")}
            >
              {(c) => <Input {...c} name="destination_school" maxLength={200} autoComplete="off" />}
            </Field>
          ) : null}
          <Field
            id="movement-date"
            label="Data de efetivação"
            hint={
              ENTERS.includes(kind)
                ? "Até hoje."
                : "Com data futura, a movimentação fica agendada e é aplicada no dia."
            }
            {...err("effective_date")}
          >
            {(c) => (
              <Input
                {...c}
                type="date"
                value={date}
                {...(ENTERS.includes(kind) ? { max: today } : {})}
                onChange={(e) => setDate(e.target.value)}
              />
            )}
          </Field>
          <Field id="movement-reason" label="Motivo" {...err("reason")}>
            {(c) => <Input {...c} name="reason" maxLength={1000} autoComplete="off" />}
          </Field>
          {leaves && others.length > 0 ? (
            <InlineAlert tone="warning" title="Há outra matrícula vigente">
              O aluno também tem matrícula em {others.join(", ")}. Ela não é alterada por esta
              movimentação.
            </InlineAlert>
          ) : null}
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => toggle(false)}>
              Voltar
            </Button>
            <Button
              type="submit"
              variant={leaves ? "danger" : "primary"}
              loading={pending}
              disabled={
                !kind || !date || (isTransfer && !groupId) || (isFull === true && !canOverride)
              }
            >
              {date > today ? "Agendar" : "Registrar"}
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}

/** Histórico das movimentações, com declaração de transferência e desfazer agendamento. */
export function MovementHistory({ items, canManage }: { items: Movement[]; canManage: boolean }) {
  const { run, pending, error } = useAction();

  async function openStatement(id: string) {
    const result = await run(
      () => bff<S["ContractDownload"]>("POST", `enrollment/movements/${id}/statement`),
      { refresh: false },
    );
    if (result.ok) window.open(browserDownloadUrl(result.data.url), "_blank", "noopener");
  }

  return (
    <div className="flex flex-col gap-3">
      {error ? (
        <InlineAlert tone="danger" title="Não foi possível concluir">
          {error.detail}
        </InlineAlert>
      ) : null}
      <ul aria-label="Movimentações da matrícula" className="divide-border flex flex-col divide-y">
        {items.map((m) => {
          const st = movementStatus(m.status);
          return (
            <li key={m.id} className="flex flex-wrap items-start justify-between gap-3 py-3">
              <div className="text-sm">
                <p className="flex flex-wrap items-center gap-2 font-medium">
                  {movementKind(m.kind)} <StatusBadge tone={st.tone}>{st.label}</StatusBadge>
                </p>
                <p>{movementRoute(m)}</p>
                <p className="text-text-muted">
                  Efetivação em {formatDate(m.effective_date)} · {m.reason}
                </p>
              </div>
              {canManage && m.has_statement ? (
                <Button
                  variant="secondary"
                  size="sm"
                  loading={pending}
                  onClick={() => void openStatement(m.id)}
                >
                  <FileText aria-hidden="true" />
                  Declaração
                </Button>
              ) : null}
              {canManage && m.status === "scheduled" ? (
                <Button
                  variant="secondary"
                  size="sm"
                  loading={pending}
                  onClick={() =>
                    void run(() => bff("POST", `enrollment/movements/${m.id}/withdraw`))
                  }
                >
                  <Undo2 aria-hidden="true" />
                  Desfazer agendamento
                </Button>
              ) : null}
            </li>
          );
        })}
      </ul>
    </div>
  );
}
