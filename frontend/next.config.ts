import type { NextConfig } from "next";

/**
 * Configuração do Next.js (ADR-0011 e ADR-0022).
 *
 * - `output: "standalone"` gera um servidor Node mínimo para a imagem de contêiner.
 * - Os cabeçalhos de segurança dinâmicos (CSP com nonce) ficam em `src/proxy.ts`;
 *   aqui ficam apenas os estáticos, aplicados também às rotas `/api`.
 */
const nextConfig: NextConfig = {
  output: "standalone",
  poweredByHeader: false,
  reactStrictMode: true,
  async headers() {
    return [
      {
        source: "/:path*",
        headers: [
          // O navegador só considera em HTTPS. Sem `preload`: a inclusão na lista é decisão do dono do domínio.
          { key: "Strict-Transport-Security", value: "max-age=31536000; includeSubDomains" },
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
          { key: "X-Frame-Options", value: "DENY" },
          {
            key: "Permissions-Policy",
            value: "camera=(), microphone=(), geolocation=(), payment=(), usb=()",
          },
          { key: "Cross-Origin-Opener-Policy", value: "same-origin" },
        ],
      },
      {
        source: "/api/:path*",
        headers: [{ key: "Cache-Control", value: "no-store" }],
      },
    ];
  },
};

export default nextConfig;
