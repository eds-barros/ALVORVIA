"use client";

import { Archive, Check, CheckCheck, Pencil, Plus, Send } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { DeleteButton, FormDialog, TEXTAREA } from "@/components/curriculum/catalog";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import type { components } from "@/lib/api/schema";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";
import { categoryLabel, channelLabel, PUSH_PENDING_HINT } from "@/lib/communication";

type Announcement = components["schemas"]["Announcement"];
type AudienceOptions = components["schemas"]["AudienceOptions"];
type InboxItem = components["schemas"]["InboxItem"];
type Preference = components["schemas"]["Preference"];
type MessageTemplate = components["schemas"]["MessageTemplate"];

function text(data: FormData, name: string): string {
  return String(data.get(name) ?? "").trim();
}

export function announcementBody(data: FormData): Record<string, unknown> {
  return {
    title: text(data, "title"),
    body: text(data, "body"),
    unit_ids: data.getAll("unit_ids").map(String),
    role_codes: data.getAll("role_codes").map(String),
    class_group_ids: data.getAll("class_group_ids").map(String),
    requires_ack: data.get("requires_ack") === "on",
    send_email: data.get("send_email") === "on",
    expires_on: text(data, "expires_on") || null,
  };
}

function CheckList({
  legend,
  hint,
  name,
  items,
  selected,
  error,
}: {
  legend: string;
  hint: string;
  name: string;
  items: readonly { id: string; name: string }[];
  selected: readonly string[];
  error?: string;
}) {
  return (
    <fieldset className="border-border rounded-md border p-3 sm:col-span-2">
      <legend className="px-1 text-sm font-medium">{legend}</legend>
      <p className="text-text-muted mb-2 text-xs">{hint}</p>
      {error ? (
        <p role="alert" className="text-danger mb-2 text-sm font-medium">
          {error}
        </p>
      ) : null}
      {items.length === 0 ? (
        <p className="text-text-muted text-sm">Nenhuma opção disponível.</p>
      ) : (
        <ul className="grid gap-1 sm:grid-cols-2">
          {items.map((item) => (
            <li key={item.id}>
              <label className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  name={name}
                  value={item.id}
                  defaultChecked={selected.includes(item.id)}
                  className="size-4"
                />
                {item.name}
              </label>
            </li>
          ))}
        </ul>
      )}
    </fieldset>
  );
}

/** Redação de comunicado com público por unidade, perfil e turma (RF-COM-001). Salva como rascunho. */
export function AnnouncementFormDialog({
  options,
  initial,
}: {
  options: AudienceOptions;
  initial?: Announcement;
}) {
  const router = useRouter();
  const { run, pending, error, setError } = useAction();
  const unitNames = Object.fromEntries(options.units.map((u) => [u.id, u.name]));
  const groups = options.class_groups.map((g) => ({
    id: g.id,
    name: options.units.length > 1 ? `${g.name} (${unitNames[g.unit_id] ?? ""})` : g.name,
  }));

  async function onSubmit(data: FormData) {
    const body = announcementBody(data);
    const result = await run<Announcement>(() =>
      initial
        ? bff("PUT", `communication/announcements/${initial.id}`, body)
        : bff("POST", "communication/announcements", body),
    );
    if (result.ok && !initial) router.push(`/app/comunicacao/${result.data.id}`);
    return result.ok;
  }

  return (
    <FormDialog
      trigger={(open) =>
        initial ? (
          <Button variant="secondary" onClick={open}>
            <Pencil aria-hidden="true" />
            Editar
          </Button>
        ) : (
          <Button onClick={open}>
            <Plus aria-hidden="true" />
            Novo comunicado
          </Button>
        )
      }
      title={initial ? "Editar comunicado" : "Novo comunicado"}
      description="O comunicado fica como rascunho até ser publicado. Sem filtros, alcança todos os usuários."
      submitLabel={initial ? "Salvar" : "Salvar rascunho"}
      errorTitle="Não foi possível salvar o comunicado"
      onSubmit={onSubmit}
      error={error}
      pending={pending}
      reset={() => setError(null)}
    >
      {(err) => (
        <>
          <Field id="ann-title" label="Título" className="sm:col-span-2" {...err("title")}>
            {(control) => (
              <Input
                {...control}
                name="title"
                defaultValue={initial?.title ?? ""}
                maxLength={160}
              />
            )}
          </Field>
          <Field id="ann-body" label="Texto" className="sm:col-span-2" {...err("body")}>
            {(control) => (
              <textarea
                {...control}
                name="body"
                rows={6}
                defaultValue={initial?.body ?? ""}
                className={TEXTAREA}
              />
            )}
          </Field>
          <CheckList
            legend="Unidades"
            hint="Nenhuma marcada = todas as unidades."
            name="unit_ids"
            items={options.units}
            selected={initial?.unit_ids ?? []}
            {...err("unit_ids")}
          />
          <CheckList
            legend="Perfis"
            hint="Nenhum marcado = todos os perfis."
            name="role_codes"
            items={options.roles}
            selected={initial?.role_codes ?? []}
            {...err("role_codes")}
          />
          <CheckList
            legend="Turmas"
            hint="Restringe aos professores alocados nas turmas marcadas."
            name="class_group_ids"
            items={groups}
            selected={initial?.class_group_ids ?? []}
            {...err("class_group_ids")}
          />
          <Field id="ann-expires" label="Visível até" optional {...err("expires_on")}>
            {(control) => (
              <Input
                {...control}
                name="expires_on"
                type="date"
                defaultValue={initial?.expires_on ?? ""}
              />
            )}
          </Field>
          <div className="flex flex-col justify-end gap-2">
            <label className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                name="requires_ack"
                defaultChecked={initial?.requires_ack ?? false}
                className="size-4"
              />
              Pedir confirmação de leitura
            </label>
            <label className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                name="send_email"
                defaultChecked={initial?.send_email ?? true}
                className="size-4"
              />
              Avisar por e-mail
            </label>
          </div>
        </>
      )}
    </FormDialog>
  );
}

/** Publicar (com a contagem de destinatários), arquivar ou excluir o rascunho. */
export function AnnouncementActions({ announcement }: { announcement: Announcement }) {
  const [target, setTarget] = useState<"publish" | "archive" | null>(null);
  const [recipients, setRecipients] = useState<number | null>(null);
  const { run, pending, error, setError } = useAction();

  async function askPublish() {
    setError(null);
    setRecipients(null);
    setTarget("publish");
    const result = await run<{ recipients: number }>(
      () =>
        bff("POST", "communication/audience-preview", {
          unit_ids: announcement.unit_ids,
          role_codes: announcement.role_codes,
          class_group_ids: announcement.class_group_ids,
        }),
      { refresh: false },
    );
    if (result.ok) setRecipients(result.data.recipients);
  }

  async function confirm() {
    const result = await run(() =>
      bff("POST", `communication/announcements/${announcement.id}/${target}`),
    );
    if (result.ok) setTarget(null);
  }

  const publishText =
    recipients === null
      ? "Calculando os destinatários…"
      : recipients === 0
        ? "Nenhum destinatário corresponde ao público escolhido. Edite o público antes de publicar."
        : `${recipients} destinatário(s) vão receber o comunicado${
            announcement.send_email ? " e um e-mail" : ""
          }. Depois de publicado, ele não pode ser alterado.`;

  return (
    <span className="inline-flex flex-wrap gap-2">
      {announcement.status === "draft" ? (
        <>
          <Button onClick={askPublish}>
            <Send aria-hidden="true" />
            Publicar
          </Button>
          <DeleteButton
            path={`communication/announcements/${announcement.id}`}
            name={`o rascunho ${announcement.title}`}
            consequence="O rascunho será excluído."
          />
        </>
      ) : null}
      {announcement.status === "published" ? (
        <Button variant="secondary" onClick={() => setTarget("archive")}>
          <Archive aria-hidden="true" />
          Arquivar
        </Button>
      ) : null}
      {target ? (
        <ConfirmDialog
          open
          onOpenChange={(value) => {
            if (!value) setTarget(null);
            setError(null);
          }}
          title={target === "publish" ? "Publicar comunicado?" : "Arquivar comunicado?"}
          consequence={
            error
              ? error.detail
              : target === "publish"
                ? publishText
                : "O comunicado sai das caixas de entrada. As confirmações de leitura são mantidas."
          }
          confirmLabel={target === "publish" ? "Publicar" : "Arquivar"}
          confirmDisabled={target === "publish" && !recipients}
          loading={pending}
          onConfirm={confirm}
        />
      ) : null}
    </span>
  );
}

// ------------------------------------------------------------------ caixa de entrada

/** Leitura e confirmação de leitura pelo destinatário. */
export function InboxItemActions({ item }: { item: InboxItem }) {
  const { run, pending, error } = useAction();
  const needsAck = item.requires_ack && !item.acknowledged_at;

  return (
    <div className="flex flex-col items-start gap-2">
      {error ? (
        <p role="alert" className="text-danger text-sm">
          {error.detail}
        </p>
      ) : null}
      {needsAck ? (
        <Button
          size="sm"
          loading={pending}
          onClick={() => run(() => bff("POST", `communication/inbox/${item.id}/acknowledge`))}
        >
          <CheckCheck aria-hidden="true" />
          Confirmar leitura
        </Button>
      ) : !item.read_at ? (
        <Button
          size="sm"
          variant="secondary"
          loading={pending}
          onClick={() => run(() => bff("POST", `communication/inbox/${item.id}/read`))}
        >
          <Check aria-hidden="true" />
          Marcar como lido
        </Button>
      ) : null}
    </div>
  );
}

/** Preferências de notificação por categoria e canal (RF-COM-003). */
export function PreferencesForm({ preferences }: { preferences: readonly Preference[] }) {
  const { run, pending, error } = useAction();

  return (
    <div className="flex flex-col gap-2">
      {error ? (
        <p role="alert" className="text-danger text-sm">
          {error.detail}
        </p>
      ) : null}
      <ul className="flex flex-col gap-2">
        {preferences.map((p) => (
          <li key={`${p.category}-${p.channel}`}>
            <label className="flex items-start gap-2 text-sm">
              <input
                type="checkbox"
                className="mt-0.5 size-4"
                checked={p.enabled}
                disabled={pending}
                onChange={(event) =>
                  run(() =>
                    bff("PUT", "communication/preferences", {
                      category: p.category,
                      channel: p.channel,
                      enabled: event.currentTarget.checked,
                    }),
                  )
                }
              />
              <span>
                {categoryLabel(p.category)} por {channelLabel(p.channel).toLowerCase()}
                {p.channel === "push" ? (
                  <span className="text-text-muted block text-xs">{PUSH_PENDING_HINT}</span>
                ) : null}
              </span>
            </label>
          </li>
        ))}
      </ul>
    </div>
  );
}

// ------------------------------------------------------------------ modelos de mensagem

export function templateBody(data: FormData): Record<string, unknown> {
  return {
    code: text(data, "code"),
    name: text(data, "name"),
    channel: text(data, "channel") || "email",
    subject: text(data, "subject"),
    body: text(data, "body"),
    is_active: data.get("is_active") === "on",
  };
}

/** Cadastro e edição de modelo de mensagem. O código não muda depois de criado. */
export function TemplateFormDialog({ initial }: { initial?: MessageTemplate }) {
  const { run, pending, error, setError } = useAction();

  async function onSubmit(data: FormData) {
    const body = templateBody(data);
    const result = await run(() =>
      initial
        ? bff("PUT", `communication/templates/${initial.id}`, {
            ...body,
            code: initial.code,
            channel: initial.channel,
          })
        : bff("POST", "communication/templates", body),
    );
    return result.ok;
  }

  return (
    <FormDialog
      trigger={(open) =>
        initial ? (
          <Button variant="ghost" size="sm" onClick={open} aria-label={`Editar ${initial.name}`}>
            <Pencil aria-hidden="true" />
          </Button>
        ) : (
          <Button onClick={open}>
            <Plus aria-hidden="true" />
            Novo modelo
          </Button>
        )
      }
      title={initial ? "Editar modelo" : "Novo modelo"}
      description="Use ${name}, ${title} e ${body} para inserir o nome do destinatário e o comunicado."
      submitLabel="Salvar"
      errorTitle="Não foi possível salvar o modelo"
      onSubmit={onSubmit}
      error={error}
      pending={pending}
      reset={() => setError(null)}
    >
      {(err) => (
        <>
          <Field id="tpl-code" label="Código" {...err("code")}>
            {(control) => (
              <Input
                {...control}
                name="code"
                defaultValue={initial?.code ?? ""}
                readOnly={Boolean(initial)}
                maxLength={60}
                pattern="[a-z0-9._-]+"
              />
            )}
          </Field>
          <Field id="tpl-channel" label="Canal" {...err("channel")}>
            {(control) => (
              <Select
                {...control}
                name="channel"
                defaultValue={initial?.channel ?? "email"}
                disabled={Boolean(initial)}
              >
                <option value="email">{channelLabel("email")}</option>
                <option value="push">{channelLabel("push")}</option>
              </Select>
            )}
          </Field>
          <Field id="tpl-name" label="Nome" className="sm:col-span-2" {...err("name")}>
            {(control) => (
              <Input {...control} name="name" defaultValue={initial?.name ?? ""} maxLength={120} />
            )}
          </Field>
          <Field
            id="tpl-subject"
            label="Assunto ou título"
            className="sm:col-span-2"
            {...err("subject")}
          >
            {(control) => (
              <Input
                {...control}
                name="subject"
                defaultValue={initial?.subject ?? ""}
                maxLength={200}
              />
            )}
          </Field>
          <Field id="tpl-body" label="Corpo" className="sm:col-span-2" {...err("body")}>
            {(control) => (
              <textarea
                {...control}
                name="body"
                rows={6}
                defaultValue={initial?.body ?? ""}
                className={TEXTAREA}
              />
            )}
          </Field>
          <label className="flex items-center gap-2 text-sm sm:col-span-2">
            <input
              type="checkbox"
              name="is_active"
              defaultChecked={initial?.is_active ?? true}
              className="size-4"
            />
            Modelo ativo
          </label>
        </>
      )}
    </FormDialog>
  );
}
