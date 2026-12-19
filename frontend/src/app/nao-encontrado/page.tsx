import { notFound } from "next/navigation";

/** Destino do rewrite do `proxy.ts` para hosts ou áreas inválidos: responde 404. */
export default function NotFoundRewrite() {
  notFound();
}
