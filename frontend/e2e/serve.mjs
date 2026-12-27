// Serve o build de produção como a imagem de contêiner (infra/docker/frontend.Dockerfile).
import { cpSync, existsSync } from "node:fs";

if (!existsSync(".next/standalone/server.js"))
    throw new Error("Rode `pnpm build` antes dos testes.");
cpSync(".next/static", ".next/standalone/.next/static", { recursive: true });
cpSync("public", ".next/standalone/public", { recursive: true });
await import("../.next/standalone/server.js");
