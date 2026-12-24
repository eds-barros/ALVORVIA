"use client";

import { useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { CopyButton } from "@/components/ui/copy-button";
import { Field } from "@/components/ui/field";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";
import { GATEWAY_NAMES, type Gateway } from "@/lib/finance";

const name = (provider: string) => GATEWAY_NAMES[provider] ?? provider;

/** Conta do gateway em nome da escola. A chave de API entra e nunca volta (RN-FIN-010). */
export function GatewayForm({ gateway, origin }: { gateway: Gateway; origin: string }) {
  const { run, pending, error } = useAction();
  const [current, setCurrent] = useState(gateway);
  const [provider, setProvider] = useState(gateway.provider || gateway.providers[0] || "");
  const [sandbox, setSandbox] = useState(gateway.is_sandbox);
  const [apiKey, setApiKey] = useState("");
  const [saved, setSaved] = useState(false);
  const err = (field: string) => {
    const message = error?.fieldErrors[field];
    return message ? { error: message } : {};
  };

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaved(false);
    const result = await run(() =>
      bff<Gateway>("PUT", "finance/gateway", { provider, is_sandbox: sandbox, api_key: apiKey }),
    );
    if (!result.ok) return;
    setCurrent(result.data);
    setApiKey("");
    setSaved(true);
  }

  return (
    <div className="flex max-w-2xl flex-col gap-4">
      <Card>
        <CardHeader>
          <CardTitle>Conta da escola</CardTitle>
          <CardDescription>
            {current.provider
              ? `Em uso: ${name(current.provider)}, ambiente de ${current.is_sandbox ? "testes" : "produção"}.`
              : "Nenhum gateway configurado. Sem ele, só a baixa manual funciona."}
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={onSubmit} noValidate className="flex flex-col gap-4">
            {error ? (
              <InlineAlert tone="danger" title="Não foi possível salvar">
                {error.detail}
              </InlineAlert>
            ) : null}
            {saved ? <InlineAlert tone="success" title="Gateway salvo" /> : null}
            <Field id="gateway-provider" label="Provedor" {...err("provider")}>
              {(c) => (
                <Select {...c} value={provider} onChange={(e) => setProvider(e.target.value)}>
                  {gateway.providers.map((p) => (
                    <option key={p} value={p}>
                      {name(p)}
                    </option>
                  ))}
                </Select>
              )}
            </Field>
            <Field
              id="gateway-env"
              label="Ambiente"
              hint={
                gateway.production_allowed
                  ? "Em produção, as cobranças são reais."
                  : "A produção é liberada depois da homologação do gateway."
              }
              {...err("is_sandbox")}
            >
              {(c) => (
                <Select
                  {...c}
                  value={sandbox ? "sandbox" : "production"}
                  onChange={(e) => setSandbox(e.target.value === "sandbox")}
                >
                  <option value="sandbox">Testes (sandbox)</option>
                  {gateway.production_allowed ? <option value="production">Produção</option> : null}
                </Select>
              )}
            </Field>
            {provider === "fake" ? null : (
              <Field
                id="gateway-key"
                label="Chave de API"
                hint="Criada no painel do provedor. É guardada criptografada e não aparece de novo."
                {...err("api_key")}
              >
                {(c) => (
                  <Input
                    {...c}
                    type="password"
                    value={apiKey}
                    maxLength={500}
                    autoComplete="off"
                    onChange={(e) => setApiKey(e.target.value)}
                  />
                )}
              </Field>
            )}
            <div>
              <Button type="submit" loading={pending}>
                Salvar
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>
      {current.webhook_path && current.provider !== "fake" ? (
        <Card>
          <CardHeader>
            <CardTitle>Aviso de pagamento (webhook)</CardTitle>
            <CardDescription>
              Cadastre no painel do provedor, com os eventos de cobrança. Sem isso, a baixa pode
              levar até um dia.
            </CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col gap-4 text-sm">
            <div>
              <p className="font-medium">Endereço</p>
              <p className="mb-2 font-mono break-all">{`${origin}${current.webhook_path}`}</p>
              <CopyButton
                variant="secondary"
                size="sm"
                value={`${origin}${current.webhook_path}`}
                success="Endereço copiado."
              >
                Copiar endereço
              </CopyButton>
            </div>
            {current.webhook_secret ? (
              <InlineAlert tone="warning" title="Copie o token agora: ele não aparece de novo">
                <p className="my-2 font-mono break-all">{current.webhook_secret}</p>
                <CopyButton
                  variant="secondary"
                  size="sm"
                  value={current.webhook_secret}
                  success="Token copiado."
                >
                  Copiar token
                </CopyButton>
              </InlineAlert>
            ) : null}
          </CardContent>
        </Card>
      ) : null}
    </div>
  );
}
