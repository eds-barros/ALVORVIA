import { handleBffRequest } from "@/lib/bff/handler";
import { getServerConfig } from "@/lib/config";

/**
 * BFF: `/api/bff/<caminho>` → `<API_INTERNAL_URL>/api/v1/<caminho>/` (ADR-0011).
 * O navegador nunca recebe nem envia o JWT; ele vive em cookie httpOnly.
 */
export const dynamic = "force-dynamic";

type Context = { params: Promise<{ path: string[] }> };

async function handle(request: Request, context: Context): Promise<Response> {
  const { path } = await context.params;
  return handleBffRequest(request, path, getServerConfig());
}

export const GET = handle;
export const POST = handle;
export const PUT = handle;
export const PATCH = handle;
export const DELETE = handle;
