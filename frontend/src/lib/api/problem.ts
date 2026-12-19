/**
 * Formato de erro da API (inspirado na RFC 9457), idêntico ao do backend
 * (`apps.core.api.exceptions`): `{type, code, detail, errors, request_id}`.
 */
export const PROBLEM_BASE = "https://docs.alvorvia.com.br/erros/";

export interface Problem {
  type: string;
  code: string;
  detail: string;
  errors: Record<string, unknown>;
  request_id: string;
}

export function problemBody(code: string, detail: string, requestId: string): Problem {
  return { type: `${PROBLEM_BASE}${code}`, code, detail, errors: {}, request_id: requestId };
}

export function problemResponse(
  status: number,
  code: string,
  detail: string,
  requestId: string,
): Response {
  return new Response(JSON.stringify(problemBody(code, detail, requestId)), {
    status,
    headers: {
      "Content-Type": "application/problem+json",
      "Cache-Control": "no-store",
      "X-Request-ID": requestId,
    },
  });
}

export function isProblem(value: unknown): value is Problem {
  if (typeof value !== "object" || value === null) return false;
  const candidate = value as Record<string, unknown>;
  return typeof candidate.code === "string" && typeof candidate.detail === "string";
}
