"use client";

import { Plus, Search } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { FormDialog, TEXTAREA } from "@/components/curriculum/catalog";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import type { components } from "@/lib/api/schema";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";
import { formatDate } from "@/lib/format";
import { kindLabel, PRIVACY, REQUEST_KINDS, type RequestDetail } from "@/lib/privacy";

type Person = Pick<components["schemas"]["PersonList"], "id" | "display_name" | "birth_date">;

/** Pedido recebido fora do portal: balcão, telefone, e-mail ou carta. */
export function NewRequest() {
  const router = useRouter();
  const { run, pending, error, setError } = useAction();
  const [query, setQuery] = useState("");
  const [people, setPeople] = useState<Person[] | null>(null);
  const [person, setPerson] = useState<Person | null>(null);

  async function search() {
    if (query.trim().length < 2) return;
    const result = await run<Person[]>(
      () => bff("GET", `people?q=${encodeURIComponent(query.trim())}`),
      { refresh: false },
    );
    if (result.ok) setPeople(result.data);
  }

  function reset() {
    setError(null);
    setQuery("");
    setPeople(null);
    setPerson(null);
  }

  async function submit(data: FormData) {
    if (!person) {
      const message = "Busque e escolha a pessoa.";
      setError({
        status: 422,
        code: "validation_error",
        detail: message,
        fieldErrors: { person_id: message },
        retryAfterSeconds: null,
      });
      return false;
    }
    const result = await run<RequestDetail>(
      () =>
        bff("POST", "privacy/requests", {
          person_id: person.id,
          kind: data.get("kind"),
          details: data.get("details"),
        }),
      { refresh: false },
    );
    if (result.ok) router.push(`${PRIVACY}/${result.data.id}`);
    return result.ok;
  }

  return (
    <FormDialog
      trigger={(open) => (
        <Button onClick={open}>
          <Plus aria-hidden="true" />
          Registrar pedido
        </Button>
      )}
      title="Registrar pedido"
      description="Para pedidos feitos no balcão, por telefone, e-mail ou carta. O prazo começa hoje."
      submitLabel="Registrar"
      errorTitle="Não foi possível registrar"
      onSubmit={submit}
      error={error}
      pending={pending}
      reset={reset}
    >
      {(err) => (
        <>
          <Field
            id="privacy-person"
            label="De quem são os dados"
            className="sm:col-span-2"
            {...err("person_id")}
          >
            {(control) =>
              person ? (
                <div className="flex items-center justify-between gap-2">
                  <span className="font-medium">{person.display_name}</span>
                  <Button variant="ghost" size="sm" onClick={() => setPerson(null)}>
                    Trocar
                  </Button>
                </div>
              ) : (
                <div className="flex gap-2">
                  <Input
                    {...control}
                    value={query}
                    placeholder="Nome ou CPF"
                    maxLength={120}
                    autoComplete="off"
                    onChange={(e) => setQuery(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === "Enter") {
                        e.preventDefault();
                        void search();
                      }
                    }}
                  />
                  <Button variant="secondary" onClick={() => void search()}>
                    <Search aria-hidden="true" />
                    Buscar
                  </Button>
                </div>
              )
            }
          </Field>
          {people && !person ? (
            people.length > 0 ? (
              <ul
                aria-label="Pessoas encontradas"
                className="border-border divide-border max-h-48 divide-y overflow-y-auto rounded-md border text-sm sm:col-span-2"
              >
                {people.map((p) => (
                  <li key={p.id}>
                    <button
                      type="button"
                      className="hover:bg-surface-muted w-full px-3 py-2 text-left"
                      onClick={() => setPerson(p)}
                    >
                      {p.display_name}
                      {p.birth_date ? `, nascimento ${formatDate(p.birth_date)}` : ""}
                    </button>
                  </li>
                ))}
              </ul>
            ) : (
              <p role="status" className="text-text-muted text-sm sm:col-span-2">
                Ninguém encontrado com esse nome ou CPF.
              </p>
            )
          ) : null}
          <Field
            id="privacy-kind"
            label="Tipo de pedido"
            className="sm:col-span-2"
            {...err("kind")}
          >
            {(control) => (
              <Select {...control} name="kind" defaultValue="access">
                {REQUEST_KINDS.map((k) => (
                  <option key={k.value} value={k.value}>
                    {kindLabel(k.value)}
                  </option>
                ))}
              </Select>
            )}
          </Field>
          <Field
            id="privacy-details"
            label="Quem pediu e o que pediu"
            hint="Diga também como a identidade foi conferida. Não copie números de documento."
            className="sm:col-span-2"
            {...err("details")}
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
        </>
      )}
    </FormDialog>
  );
}
