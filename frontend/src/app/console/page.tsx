import { redirect } from "next/navigation";

import { getPlatformAccess } from "@/lib/server/session";

/** Entrada do Console: leva à primeira área permitida. */
export default async function ConsoleHomePage() {
  const access = await getPlatformAccess();
  if (access.permissions.includes("platform.tenant.view")) redirect("/console/instituicoes");
  if (access.permissions.includes("platform.plan.view")) redirect("/console/planos");
  redirect("/sem-permissao");
}
