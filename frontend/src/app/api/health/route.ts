/** Liveness do contêiner web (ALB/ECS). Não consulta a API para não propagar falhas em cascata. */
export const dynamic = "force-dynamic";

export function GET(): Response {
  return Response.json({ status: "ok" }, { headers: { "Cache-Control": "no-store" } });
}
