import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import {
  ImportJobActions,
  ImportProgress,
  ImportUploadForm,
  TemplateLinks,
} from "@/components/imports/imports";
import { ImportJobTable } from "@/components/imports/job-table";
import type { components } from "@/lib/api/schema";
import { fieldLabel, importFileUrl, jobStatus, readyRows, rowStatus } from "@/lib/imports";
import { axeViolations, formatViolations } from "@/test/axe";
import { jsonResponse } from "@/test/jwt";
import { routerMock } from "@/test/mocks/next-navigation";

type ImportJob = components["schemas"]["ImportJob"];

const calls: { url: string; method: string; body: unknown }[] = [];

function stubFetch(handler: (url: string, method: string) => Response = () => jsonResponse({})) {
  calls.length = 0;
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init?: RequestInit) => {
      calls.push({ url, method: init?.method ?? "GET", body: init?.body });
      return handler(url, init?.method ?? "GET");
    }),
  );
}

const problem = (status: number, code: string, detail: string, errors = {}) =>
  jsonResponse({ type: "about:blank", title: "Erro", status, code, detail, errors }, status);

const JOB: ImportJob = {
  id: "j1",
  kind: "students_guardians",
  source_system: "Legado X",
  file_name: "alunos.xlsx",
  status: "validated",
  total_rows: 10,
  valid_rows: 6,
  warning_rows: 2,
  invalid_rows: 2,
  imported_rows: 0,
  failed_rows: 0,
  created_at: "2026-12-20T10:00:00Z",
  confirmed_at: null,
  completed_at: null,
  purged_at: null,
};

beforeEach(() => {
  vi.spyOn(routerMock, "refresh");
  vi.spyOn(routerMock, "push");
});
afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  vi.useRealTimers();
});

describe("importação de matrículas em vigor", () => {
  const job: ImportJob = { ...JOB, kind: "current_enrollments", file_name: "turmas.xlsx" };

  it("avisa que a matrícula entra ativa, sem contrato nem parcelas", async () => {
    render(<ImportJobActions job={job} />);
    await userEvent.click(screen.getByRole("button", { name: "Importar 8 linha(s)" }));
    const dialog = screen.getByRole("alertdialog");
    expect(dialog).toHaveTextContent("8 aluno(s) ficam matriculados e ativos nas turmas");
    expect(dialog).toHaveTextContent("sem contrato nem parcelas");
  });

  it("baixa o modelo próprio e nomeia as colunas", () => {
    expect(importFileUrl("template", "csv", "current_enrollments")).toBe(
      "/api/bff/imports/template?file_format=csv&kind=current_enrollments",
    );
    expect(fieldLabel("periodo")).toBe("Período letivo");
    expect(fieldLabel("turma")).toBe("Turma");
  });
});

describe("lib/imports", () => {
  it("rotula situações, campos e links", () => {
    expect(jobStatus("validated")).toEqual({ label: "Aguardando confirmação", tone: "warning" });
    expect(jobStatus("x")).toEqual({ label: "x", tone: "neutral" });
    expect(rowStatus("invalid").label).toBe("Rejeitada");
    expect(rowStatus("y").tone).toBe("neutral");
    expect(fieldLabel("")).toBe("Linha");
    expect(fieldLabel("responsavel2_cpf")).toBe("Responsável 2: CPF");
    expect(fieldLabel("responsavel1_outro")).toBe("Responsável 1: outro");
    expect(fieldLabel("unidade_codigo")).toBe("Unidade");
    expect(fieldLabel("aluno_data_nascimento")).toBe("Aluno: data de nascimento");
    expect(fieldLabel("aluno_extra")).toBe("Aluno: extra");
    expect(importFileUrl("/template/", "csv")).toBe("/api/bff/imports/template?file_format=csv");
    expect(importFileUrl("jobs/j1/rejections")).toBe(
      "/api/bff/imports/jobs/j1/rejections?file_format=xlsx",
    );
    expect(readyRows(JOB)).toBe(8);
    expect(fieldLabel("valor_em_aberto")).toBe("Valor em aberto");
    expect(importFileUrl("template", "xlsx", "open_balances")).toBe(
      "/api/bff/imports/template?file_format=xlsx&kind=open_balances",
    );
  });
});

describe("envio", () => {
  it("baixa os modelos pelo BFF", () => {
    render(<TemplateLinks />);
    expect(screen.getByRole("link", { name: /Modelo XLSX/ })).toHaveAttribute(
      "href",
      "/api/bff/imports/template?file_format=xlsx",
    );
    expect(screen.getByRole("link", { name: /Modelo CSV/ })).toHaveAttribute(
      "href",
      "/api/bff/imports/template?file_format=csv",
    );
  });

  it("envia a planilha e abre o relatório", async () => {
    stubFetch(() => jsonResponse(JOB, 201));
    const user = userEvent.setup();
    const { container } = render(<ImportUploadForm />);
    await user.type(screen.getByLabelText(/Sistema de origem/), "Legado X");
    const file = new File(["a;b"], "alunos.csv", { type: "text/csv" });
    await user.upload(screen.getByLabelText("Planilha"), file);
    await user.click(screen.getByRole("button", { name: /Enviar e validar/ }));
    expect(calls[0]?.url).toBe("/api/bff/imports/jobs");
    expect(calls[0]?.method).toBe("POST");
    const body = calls[0]?.body as FormData;
    expect(body.get("source_system")).toBe("Legado X");
    expect(body.get("file")).toBeInstanceOf(File);
    expect(routerMock.push).toHaveBeenCalledWith("/app/importacao/j1");
    expect(formatViolations(await axeViolations(container))).toBe("");
  });

  it("mostra erro do arquivo no campo e erro geral no alerta", async () => {
    stubFetch(() =>
      problem(422, "import_missing_columns", "Colunas ausentes.", {
        file: ["Colunas obrigatórias ausentes: aluno_nome."],
      }),
    );
    const user = userEvent.setup();
    const { unmount } = render(<ImportUploadForm />);
    await user.click(screen.getByRole("button", { name: /Enviar e validar/ }));
    expect(screen.getByRole("alert")).toHaveTextContent("Colunas obrigatórias ausentes");
    expect(screen.getByLabelText("Planilha")).toHaveAttribute("aria-invalid", "true");
    unmount();

    stubFetch(() => problem(503, "unavailable", "Serviço indisponível."));
    render(<ImportUploadForm />);
    await user.click(screen.getByRole("button", { name: /Enviar e validar/ }));
    expect(screen.getByText("Não foi possível enviar a planilha")).toBeInTheDocument();
    expect(screen.getByText("Serviço indisponível.")).toBeInTheDocument();
    expect(routerMock.push).not.toHaveBeenCalled();
  });
});

describe("ações do lote", () => {
  it("confirma a importação das linhas prontas", async () => {
    stubFetch(() => jsonResponse({ ...JOB, status: "importing" }, 202));
    const user = userEvent.setup();
    render(<ImportJobActions job={JOB} />);
    await user.click(screen.getByRole("button", { name: "Importar 8 linha(s)" }));
    expect(screen.getByRole("alertdialog")).toHaveTextContent(
      "8 aluno(s) serão cadastrados com seus responsáveis. 2 linha(s) rejeitada(s) ficam de fora.",
    );
    await user.click(screen.getByRole("button", { name: "Importar" }));
    expect(calls[0]).toMatchObject({ url: "/api/bff/imports/jobs/j1/confirm", method: "POST" });
    expect(routerMock.refresh).toHaveBeenCalled();
    expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument();
  });

  it("cancela o lote e mostra o erro da API", async () => {
    stubFetch(() => problem(409, "import_job_not_pending", "Este lote já foi confirmado."));
    const user = userEvent.setup();
    render(<ImportJobActions job={JOB} />);
    await user.click(screen.getByRole("button", { name: /Cancelar lote/ }));
    expect(screen.getByRole("alertdialog")).toHaveTextContent("O lote é descartado");
    await user.click(screen.getByRole("button", { name: "Cancelar lote" }));
    expect(calls[0]?.url).toBe("/api/bff/imports/jobs/j1/cancel");
    expect(screen.getByRole("alertdialog")).toHaveTextContent("Este lote já foi confirmado.");
    await user.click(screen.getByRole("button", { name: "Voltar" }));
    expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument();
  });

  it("some fora da confirmação e bloqueia lote sem linhas prontas", () => {
    const { container, rerender } = render(
      <ImportJobActions job={{ ...JOB, status: "completed" }} />,
    );
    expect(container).toBeEmptyDOMElement();
    rerender(<ImportJobActions job={{ ...JOB, valid_rows: 0, warning_rows: 0 }} />);
    expect(screen.getByRole("button", { name: "Importar 0 linha(s)" })).toBeDisabled();
  });

  it("recarrega a página durante a gravação", () => {
    vi.useFakeTimers();
    const { unmount } = render(<ImportProgress intervalMs={1000} />);
    expect(screen.getByText("Importação em andamento")).toBeInTheDocument();
    act(() => vi.advanceTimersByTime(2100));
    expect(routerMock.refresh).toHaveBeenCalledTimes(2);
    unmount();
    act(() => vi.advanceTimersByTime(2000));
    expect(routerMock.refresh).toHaveBeenCalledTimes(2);
  });
});

describe("saldos em aberto", () => {
  const balances: ImportJob = { ...JOB, kind: "open_balances" };

  it("envia o tipo do lote e baixa o modelo de saldos", async () => {
    stubFetch(() => jsonResponse(balances, 201));
    const user = userEvent.setup();
    render(
      <>
        <TemplateLinks kind="open_balances" />
        <ImportUploadForm kind="open_balances" />
      </>,
    );
    expect(screen.getByRole("link", { name: /Modelo CSV/ })).toHaveAttribute(
      "href",
      "/api/bff/imports/template?file_format=csv&kind=open_balances",
    );
    expect(screen.getByText(/mesmo nome da importação de alunos/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /Enviar e validar/ }));
    expect((calls[0]?.body as FormData).get("kind")).toBe("open_balances");
  });

  it("explica o efeito antes de confirmar", async () => {
    const user = userEvent.setup();
    render(<ImportJobActions job={balances} />);
    await user.click(screen.getByRole("button", { name: "Importar 8 linha(s)" }));
    expect(screen.getByRole("alertdialog")).toHaveTextContent(
      "8 saldo(s) serão lançados no Financeiro",
    );
    expect(screen.getByRole("alertdialog")).toHaveTextContent("cancele-o na lista de parcelas");
  });

  it("lista os lotes enviados", async () => {
    const { container } = render(
      <ImportJobTable
        jobs={[
          balances,
          { ...balances, id: "j2", status: "completed", imported_rows: 7, failed_rows: 1 },
        ]}
      />,
    );
    expect(screen.getAllByRole("link")[1]).toHaveAttribute("href", "/app/importacao/j2");
    expect(screen.getByText("8 prontas, 2 rejeitada(s)")).toBeInTheDocument();
    expect(screen.getByText("7 importada(s), 1 falha(s)")).toBeInTheDocument();
    expect(formatViolations(await axeViolations(container))).toBe("");
  });
});
