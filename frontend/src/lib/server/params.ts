/** Leitura segura de `searchParams` para montar consultas à API. */
export type SearchParams = Record<string, string | string[] | undefined>;

export function param(params: SearchParams, name: string, max = 120): string {
  const value = params[name];
  return typeof value === "string" ? value.trim().slice(0, max) : "";
}

/** Monta a query string só com os valores preenchidos. */
export function queryString(values: Record<string, string>): string {
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(values)) if (value) query.set(key, value);
  const text = query.toString();
  return text ? `?${text}` : "";
}

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export function isUuid(value: string): boolean {
  return UUID.test(value);
}
