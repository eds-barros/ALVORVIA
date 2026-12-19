import { handleAuthAction } from "@/lib/auth/actions";
import { getServerConfig } from "@/lib/config";

/**
 * Autenticação pelo BFF: `/api/auth/<ação>` (ver `lib/auth/actions.ts`).
 * Os tokens ficam em cookies httpOnly; o navegador recebe só a próxima etapa do fluxo.
 */
export const dynamic = "force-dynamic";

type Context = { params: Promise<{ action: string }> };

export async function POST(request: Request, context: Context): Promise<Response> {
  const { action } = await context.params;
  return handleAuthAction(action, request, getServerConfig());
}
