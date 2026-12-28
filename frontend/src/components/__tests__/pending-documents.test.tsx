import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { PendingDocumentsTable } from "@/components/enrollment/pending-documents-table";
import { buildDashboard } from "@/lib/dashboard";
import { activeNavItemId, BACKOFFICE_NAV } from "@/lib/navigation";

const ROW = {
  enrollment_id: "e1",
  student_name: "Lia Souza",
  registration_number: "2026-1",
  unit_name: "Sede",
  class_group_name: "1º A",
  enrollment_status: "pending" as const,
  blocks_confirmation: true,
  documents: [
    {
      kind: "birth_certificate",
      kind_label: "Certidão de nascimento",
      holder: "student" as const,
      person_id: "p1",
      person_name: "Lia Souza",
      status: "pending" as const,
    },
    {
      kind: "cpf",
      kind_label: "CPF",
      holder: "financial_guardian" as const,
      person_id: "p2",
      person_name: "Rita Souza",
      status: "missing" as const,
    },
  ],
};

describe("Documentos pendentes", () => {
  it("mostra o que falta, de quem é e o caminho para resolver", () => {
    render(<PendingDocumentsTable rows={[ROW]} canOpenDocuments />);
    expect(screen.getByRole("link", { name: "Lia Souza" })).toHaveAttribute(
      "href",
      "/app/matriculas/e1",
    );
    expect(screen.getByText("Impede efetivar")).toBeInTheDocument();
    const [own, guardian] = screen.getAllByRole("listitem");
    expect(within(own!).getByText("Aguardando conferência")).toBeInTheDocument();
    expect(within(own!).getByText("Do aluno")).toBeInTheDocument();
    expect(within(guardian!).getByText("De Rita Souza")).toBeInTheDocument();
    expect(
      screen.getByRole("link", { name: "CPF: abrir documentos de Rita Souza" }),
    ).toHaveAttribute("href", "/app/pessoas/p2?aba=documentos");
  });

  it("não oferece o cadastro a quem não pode ver os documentos", () => {
    render(
      <PendingDocumentsTable
        rows={[{ ...ROW, blocks_confirmation: false }]}
        canOpenDocuments={false}
      />,
    );
    expect(screen.getAllByRole("link")).toHaveLength(1);
    expect(screen.queryByText("Impede efetivar")).not.toBeInTheDocument();
  });

  it("entra nas pendências do Início só quando há o que conferir", () => {
    const actions = (documentsToReview: number) =>
      buildDashboard({ today: "2026-12-28", documentsToReview }).actions;
    expect(actions(0)).toEqual([]);
    expect(actions(2)[0]).toMatchObject({
      title: "2 documentos a conferir",
      href: "/app/matriculas/documentos?situation=pending",
    });
  });

  it("destaca o item próprio no menu, e não Matrículas", () => {
    expect(activeNavItemId(BACKOFFICE_NAV, "/app/matriculas/documentos")).toBe("pendingDocuments");
    expect(activeNavItemId(BACKOFFICE_NAV, "/app/matriculas/nova")).toBe("enrollment");
  });
});
