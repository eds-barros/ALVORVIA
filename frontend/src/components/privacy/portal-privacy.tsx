"use client";

import { Send } from "lucide-react";
import { useState, type FormEvent } from "react";

import { TEXTAREA } from "@/components/curriculum/catalog";
import { FileButtons } from "@/components/privacy/file-buttons";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ConfirmDialog } from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Select } from "@/components/ui/select";
import { StatusBadge } from "@/components/ui/status-badge";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";
import { formatDate, formatDateTime } from "@/lib/format";
import {
  isRunning,
  kindLabel,
  needsDetails,
  REQUEST_KINDS,
  requestStatus,
  type PortalConsent,
  type PortalPrivacy,
  type PortalRequest,
  type RequestKind,
} from "@/lib/privacy";

/** Pedido do titular ou do responsável legal pelo aluno menor (HU-POR-004). */
export function PortalRequestForm({ data }: { data: PortalPrivacy }) {
  const { run, pending, error } = useAction();
  const [kind, setKind] = useState<RequestKind>("access");
  const [protocol, setProtocol] = useState<string | null>(null);
  const hint = REQUEST_KINDS.find((k) => k.value === kind)?.hint ?? "";
  const detailsError = error?.fieldErrors["details"];

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const values = new FormData(form);
    setProtocol(null);
    const result = await run<PortalRequest>(() =>
      bff("POST", "privacy/portal/requests", {
        person_id: values.get("person_id"),
        kind,
        details: values.get("details"),
      }),
    );
    if (result.ok) {
      setProtocol(result.data.protocol);
      setKind("access");
      form.reset();
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Fazer um pedido</CardTitle>
        <CardDescription>A escola responde em até {data.request_days} dias.</CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={submit} noValidate className="flex flex-col gap-4">
          {protocol ? (
            <InlineAlert tone="success" title={`Pedido enviado. Protocolo ${protocol}`}>
              Acompanhe a resposta nesta página.
            </InlineAlert>
          ) : null}
          {error && !detailsError ? (
            <InlineAlert tone="danger" title="Não foi possível enviar">
              {error.detail}
            </InlineAlert>
          ) : null}
          <Field
            id="portal-subject"
            label="De quem são os dados"
            hint="Você pode pedir por si e pelos alunos menores de idade de quem é responsável legal."
          >
            {(control) => (
              <Select {...control} name="person_id">
                {data.subjects.map((s) => (
                  <option key={s.person_id} value={s.person_id}>
                    {s.is_self ? `${s.name} (você)` : s.name}
                  </option>
                ))}
              </Select>
            )}
          </Field>
          <Field id="portal-kind" label="O que você precisa" hint={hint}>
            {(control) => (
              <Select
                {...control}
                value={kind}
                onChange={(e) => setKind(e.target.value as RequestKind)}
              >
                {REQUEST_KINDS.map((k) => (
                  <option key={k.value} value={k.value}>
                    {k.label}
                  </option>
                ))}
              </Select>
            )}
          </Field>
          {kind === "erasure" ? (
            <InlineAlert tone="warning" title="Alguns dados podem ser mantidos">
              Registros que a escola precisa guardar, como o histórico escolar e os pagamentos,
              podem continuar guardados. A resposta diz o que foi eliminado e o que foi mantido.
            </InlineAlert>
          ) : null}
          <Field
            id="portal-details"
            label="Detalhes"
            optional={!needsDetails(kind)}
            {...(detailsError ? { error: detailsError } : {})}
          >
            {(control) => (
              <textarea
                {...control}
                name="details"
                rows={4}
                maxLength={2000}
                className={TEXTAREA}
              />
            )}
          </Field>
          <div>
            <Button type="submit" loading={pending}>
              <Send aria-hidden="true" />
              Enviar pedido
            </Button>
          </div>
        </form>
      </CardContent>
    </Card>
  );
}

export function PortalRequests({ requests }: { requests: readonly PortalRequest[] }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Meus pedidos</CardTitle>
      </CardHeader>
      <CardContent>
        {requests.length === 0 ? (
          <p className="text-text-muted text-sm">Você ainda não fez nenhum pedido.</p>
        ) : (
          <ul className="divide-border divide-y">
            {requests.map((r) => {
              const status = requestStatus(r.status);
              return (
                <li key={r.id} className="flex flex-col gap-2 py-4 first:pt-0 last:pb-0">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <h3 className="font-medium">
                        {kindLabel(r.kind)}, {r.subject_name}
                      </h3>
                      <p className="text-text-muted text-sm">
                        Protocolo {r.protocol}, enviado em {formatDate(r.created_at)}
                      </p>
                    </div>
                    <StatusBadge tone={status.tone}>{status.label}</StatusBadge>
                  </div>
                  {isRunning(r.status) ? (
                    <p className="text-sm">Resposta até {formatDate(r.due_date)}.</p>
                  ) : null}
                  {r.resolution ? (
                    <p className="text-sm break-words whitespace-pre-line">{r.resolution}</p>
                  ) : null}
                  {r.can_download ? (
                    <>
                      <FileButtons path={`privacy/portal/requests/${r.id}`} protocol={r.protocol} />
                      <p className="text-text-muted text-sm">
                        Disponível até {formatDateTime(r.result_expires_at)}. Guarde os arquivos em
                        lugar seguro.
                      </p>
                    </>
                  ) : null}
                </li>
              );
            })}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}

function ConsentItem({ item }: { item: PortalConsent }) {
  const { run, pending, error } = useAction();
  const [revoking, setRevoking] = useState(false);
  const name = `${item.purpose}, ${item.subject_name}`;

  const accept = () =>
    run(() =>
      bff("POST", "privacy/portal/consents", { term_id: item.term_id, person_id: item.person_id }),
    );

  async function revoke() {
    const result = await run(() =>
      bff("POST", `privacy/portal/consents/${item.consent_id}/revoke`),
    );
    if (result.ok) setRevoking(false);
  }

  return (
    <li className="flex flex-col gap-2 py-4 first:pt-0 last:pb-0">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <h3 className="font-medium">{name}</h3>
        <StatusBadge tone={item.consent_id ? "success" : "neutral"}>
          {item.consent_id ? "Autorizado" : "Não autorizado"}
        </StatusBadge>
      </div>
      {item.granted_at ? (
        <p className="text-text-muted text-sm">Autorizado em {formatDateTime(item.granted_at)}</p>
      ) : null}
      <details className="text-sm" open={!item.consent_id}>
        <summary className="text-link cursor-pointer font-medium">
          Texto do termo (versão {item.version})
        </summary>
        <p className="mt-2 break-words whitespace-pre-line">{item.body}</p>
      </details>
      {error ? (
        <p role="alert" className="text-danger text-sm">
          {error.detail}
        </p>
      ) : null}
      <div>
        {item.consent_id ? (
          <Button
            variant="secondary"
            aria-label={`Revogar: ${name}`}
            onClick={() => setRevoking(true)}
          >
            Revogar
          </Button>
        ) : (
          <Button loading={pending} aria-label={`Autorizar: ${name}`} onClick={() => void accept()}>
            Autorizar
          </Button>
        )}
      </div>
      <ConfirmDialog
        open={revoking}
        onOpenChange={setRevoking}
        title={`Revogar: ${item.purpose}`}
        consequence={
          item.is_active
            ? "A autorização deixa de valer a partir de agora. Você pode autorizar de novo quando quiser."
            : "A autorização deixa de valer a partir de agora. Este texto não é mais oferecido pela escola."
        }
        confirmLabel="Revogar"
        destructive
        loading={pending}
        onConfirm={() => void revoke()}
      />
    </li>
  );
}

/** Autorizações opcionais, por finalidade e titular (RN-LGPD-003). */
export function PortalConsents({ consents }: { consents: readonly PortalConsent[] }) {
  if (consents.length === 0) return null;
  return (
    <Card>
      <CardHeader>
        <CardTitle>Autorizações</CardTitle>
        <CardDescription>
          Você decide se autoriza cada uso e pode mudar de ideia quando quiser.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <ul className="divide-border divide-y">
          {consents.map((item) => (
            <ConsentItem key={`${item.term_id}-${item.person_id}`} item={item} />
          ))}
        </ul>
      </CardContent>
    </Card>
  );
}
