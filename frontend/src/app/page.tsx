import { redirect } from "next/navigation";

import { getPageRequestContext } from "@/lib/server/request-context";

/** Normalmente o `proxy.ts` já redireciona "/"; esta página é a salvaguarda. */
export default async function RootPage() {
  const { hostKind } = await getPageRequestContext();
  redirect(hostKind === "console" ? "/console" : "/app");
}
