import type { Metadata } from "next";

import { PreEnrollmentPortal } from "@/components/enrollment/pre-enrollment-form";
import { Card, CardContent } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import type { components } from "@/lib/api/schema";
import { serverApiGet } from "@/lib/server/api";

export const metadata: Metadata = { title: "Pré-matrícula" };

type Offer = components["schemas"]["PreEnrollmentOffer"];

/** Página pública de pré-matrícula (HU-MAT-001): sem login, só no endereço da instituição. */
export default async function PreEnrollmentPage() {
  const result = await serverApiGet<Offer>("enrollment/public/offer/");
  if (!result.ok && result.status >= 500) throw new Error("Pré-matrícula indisponível.");
  return (
    <main id="conteudo" className="mx-auto flex min-h-dvh max-w-3xl flex-col gap-6 p-4 py-8">
      {result.ok ? (
        <>
          <header className="flex flex-col gap-1">
            <p className="text-text-muted text-sm font-semibold">{result.data.institution_name}</p>
            <h1 className="text-2xl font-semibold">Pré-matrícula</h1>
          </header>
          <Card>
            <CardContent className="pt-6">
              <PreEnrollmentPortal units={result.data.units} />
            </CardContent>
          </Card>
        </>
      ) : (
        <>
          <h1 className="text-2xl font-semibold">Pré-matrícula</h1>
          <EmptyState
            title="Pré-matrícula indisponível"
            description="Procure a secretaria da instituição."
          />
        </>
      )}
    </main>
  );
}
