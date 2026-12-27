"use client";

import { School, Search, UserRound, Users } from "lucide-react";
import Link from "next/link";
import { type KeyboardEvent, type ReactNode, useEffect, useRef, useState } from "react";

import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import type { components } from "@/lib/api/schema";
import { bff, redirectToLogin } from "@/lib/client/bff";
import type { NavItem } from "@/lib/navigation";
import { rolesLabel } from "@/lib/people";

import { NavIcon } from "./nav-icon";

type Found = components["schemas"]["SearchResult"];

const MIN = 2;
const WAIT_MS = 300;
const NOTHING: Found = { students: [], people: [], class_groups: [] };

/** Sem acento e em minúsculas, para "calendario" achar "Calendário". */
const plain = (text: string) =>
  text
    .normalize("NFD")
    .replace(/\p{Diacritic}/gu, "")
    .toLowerCase();

interface Row {
  key: string;
  href: string;
  title: string;
  detail: string;
  icon: ReactNode;
}

function groupsOf(found: Found, pages: NavItem[]): { title: string; rows: Row[] }[] {
  const icon = "size-5";
  return [
    {
      title: "Alunos",
      rows: found.students.map((s) => ({
        key: s.person_id,
        href: `/app/pessoas/${s.person_id}`,
        title: s.name,
        detail: [s.class_group_name, `RA ${s.registration_number}`, s.unit_name]
          .filter(Boolean)
          .join(", "),
        icon: <UserRound className={icon} aria-hidden />,
      })),
    },
    {
      title: "Responsáveis e equipe",
      rows: found.people.map((p) => ({
        key: p.person_id,
        href: `/app/pessoas/${p.person_id}`,
        title: p.name,
        detail: rolesLabel(p.roles),
        icon: <Users className={icon} aria-hidden />,
      })),
    },
    {
      title: "Turmas",
      rows: found.class_groups.map((g) => ({
        key: g.id,
        href: `/app/turmas/${g.id}`,
        title: g.name,
        detail: [g.period_name, g.unit_name].filter(Boolean).join(", "),
        icon: <School className={icon} aria-hidden />,
      })),
    },
    {
      title: "Páginas do sistema",
      rows: pages.map((p) => ({
        key: p.id,
        href: p.href,
        title: p.label,
        detail: p.group ?? "",
        icon: <NavIcon name={p.icon} className={icon} />,
      })),
    },
  ].filter((group) => group.rows.length > 0);
}

/** Busca geral (Ctrl+K): alunos, responsáveis, equipe, turmas e páginas do menu do usuário. */
export function GlobalSearch({ pages }: { pages: readonly NavItem[] }) {
  const [open, setOpen] = useState(false);
  const [term, setTerm] = useState("");
  // O termo de cada resposta diz se ela ainda vale para o que está digitado.
  const [answer, setAnswer] = useState<{ term: string; found: Found; error: string }>();
  const panel = useRef<HTMLDivElement>(null);
  const query = term.trim();
  const ready = query.length >= MIN;

  useEffect(() => {
    function onKey(event: globalThis.KeyboardEvent) {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setOpen(true);
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  useEffect(() => {
    if (!open || !ready) return;
    let stale = false;
    const timer = setTimeout(async () => {
      const result = await bff<Found>("POST", "people/search", { q: query });
      if (stale) return;
      if (result.ok) setAnswer({ term: query, found: result.data, error: "" });
      else if (result.error.status === 401) redirectToLogin();
      else setAnswer({ term: query, found: NOTHING, error: result.error.detail });
    }, WAIT_MS);
    return () => {
      stale = true;
      clearTimeout(timer);
    };
  }, [open, ready, query]);

  function change(next: boolean) {
    setOpen(next);
    if (!next) {
      setTerm("");
      setAnswer(undefined);
    }
  }

  /** As setas percorrem o campo e os resultados; Enter abre o primeiro. */
  function onKeyDown(event: KeyboardEvent) {
    const stops = [...(panel.current?.querySelectorAll<HTMLElement>("input, li a") ?? [])];
    if (event.key === "Enter" && event.target === stops[0]) {
      event.preventDefault();
      if (!loading) stops[1]?.click();
      return;
    }
    const step = { ArrowDown: 1, ArrowUp: -1 }[event.key];
    if (!step) return;
    event.preventDefault();
    const at = stops.indexOf(document.activeElement as HTMLElement);
    stops[Math.min(Math.max(at + step, 0), stops.length - 1)]?.focus();
  }

  const loading = ready && answer?.term !== query;
  const matches = ready ? pages.filter((p) => plain(p.label).includes(plain(query))) : [];
  const groups = ready ? groupsOf(loading ? NOTHING : (answer?.found ?? NOTHING), matches) : [];
  const total = groups.reduce((sum, group) => sum + group.rows.length, 0);
  let message = "";
  if (!ready) message = "Digite ao menos 2 letras. O CPF precisa estar completo.";
  else if (loading) message = "Buscando…";
  else if (answer?.error) message = answer.error;
  else if (total === 0) message = "Nada encontrado. Confira a grafia ou tente outra palavra.";

  return (
    <>
      <button
        type="button"
        aria-label="Buscar"
        aria-keyshortcuts="Control+K Meta+K"
        title="Buscar (Ctrl+K)"
        onClick={() => setOpen(true)}
        className="inline-flex items-center gap-2 rounded-md p-2 text-sm hover:bg-black/10 lg:mr-2 lg:w-80 lg:border lg:border-current/40 lg:bg-black/10 lg:px-3 lg:hover:bg-black/20"
      >
        <Search className="size-5 shrink-0" aria-hidden="true" />
        <span aria-hidden="true" className="hidden flex-1 truncate text-left lg:block">
          Buscar aluno, turma ou página
        </span>
        <kbd aria-hidden="true" className="hidden text-xs lg:block">
          Ctrl K
        </kbd>
      </button>
      <Dialog open={open} onOpenChange={change}>
        <DialogContent
          className="top-[8vh] max-h-[84vh] max-w-2xl translate-y-0"
          onKeyDown={onKeyDown}
        >
          <DialogTitle>Buscar</DialogTitle>
          <DialogDescription className="sr-only">
            Alunos, responsáveis, equipe, turmas e páginas do sistema.
          </DialogDescription>
          <div ref={panel} className="flex min-h-0 flex-col gap-4">
            <div className="relative">
              <Search
                className="text-text-muted pointer-events-none absolute top-1/2 left-3 size-5 -translate-y-1/2"
                aria-hidden="true"
              />
              <input
                type="search"
                aria-label="O que você procura"
                autoComplete="off"
                maxLength={100}
                value={term}
                onChange={(event) => setTerm(event.target.value)}
                placeholder="Nome, RA, CPF completo, turma ou página"
                className="border-border bg-surface text-text placeholder:text-text-muted h-12 w-full rounded-md border pr-3 pl-11 text-base"
              />
            </div>
            <p role="status" className={message ? "text-text-muted text-sm" : "sr-only"}>
              {message || `${total} ${total === 1 ? "resultado" : "resultados"}`}
            </p>
            {groups.length > 0 && (
              <div className="-mx-2 min-h-0 overflow-y-auto px-2 pb-1">
                {groups.map((group) => (
                  <section key={group.title} aria-label={group.title} className="pb-3">
                    <h3 className="text-text-muted pb-1 text-sm font-medium">{group.title}</h3>
                    <ul>
                      {group.rows.map((row) => (
                        <li key={row.key}>
                          <Link
                            href={row.href}
                            onClick={() => change(false)}
                            className="hover:bg-surface-muted focus-visible:bg-surface-muted flex items-center gap-3 rounded-md px-2 py-2 focus-visible:-outline-offset-2"
                          >
                            <span className="text-text-muted shrink-0">{row.icon}</span>
                            <span className="min-w-0">
                              <span className="block font-medium">{row.title}</span>
                              {row.detail && (
                                <span className="text-text-muted block text-sm">{row.detail}</span>
                              )}
                            </span>
                          </Link>
                        </li>
                      ))}
                    </ul>
                  </section>
                ))}
              </div>
            )}
          </div>
        </DialogContent>
      </Dialog>
    </>
  );
}
