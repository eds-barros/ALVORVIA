/**
 * Content Security Policy com nonce por requisição (ADR-0022).
 *
 * - scripts: somente os que carregam o nonce (`strict-dynamic`), sem `unsafe-inline`;
 * - estilos: `unsafe-inline` é aceito porque o React renderiza atributos `style` no servidor
 *   e os primitivos Radix posicionam elementos com estilos inline. O risco de injeção de CSS
 *   é bem menor que o de script e está registrado no ADR-0022;
 * - `img-src` aceita a origem do bucket de documentos (`DOCUMENTS_FILES_ORIGIN`), para as fotos;
 * - `connect-src 'self'`: o navegador só fala com o BFF; a API nunca é chamada diretamente.
 */
export function generateNonce(): string {
  const bytes = new Uint8Array(16);
  crypto.getRandomValues(bytes);
  return btoa(String.fromCharCode(...bytes));
}

export function buildCsp(
  nonce: string,
  options: { dev: boolean; filesOrigin?: string | undefined },
): string {
  // Fotos de pessoas vêm por URL pré-assinada do bucket de documentos (ADR-0012).
  const files = options.filesOrigin ? [options.filesOrigin] : [];
  const directives: Record<string, string[]> = {
    "default-src": ["'self'"],
    "script-src": [
      "'self'",
      `'nonce-${nonce}'`,
      "'strict-dynamic'",
      ...(options.dev ? ["'unsafe-eval'"] : []),
    ],
    "style-src": ["'self'", "'unsafe-inline'"],
    "img-src": ["'self'", "blob:", "data:", ...files],
    "font-src": ["'self'"],
    "connect-src": ["'self'", ...(options.dev ? ["ws:"] : [])],
    "worker-src": ["'self'"],
    "manifest-src": ["'self'"],
    "object-src": ["'none'"],
    "base-uri": ["'self'"],
    "form-action": ["'self'"],
    "frame-ancestors": ["'none'"],
  };
  const parts = Object.entries(directives).map(([name, values]) => `${name} ${values.join(" ")}`);
  if (!options.dev) parts.push("upgrade-insecure-requests");
  return parts.join("; ");
}
