/**
 * Substituto de `next/navigation` para testes (Vitest) e Storybook (Vite puro), onde o
 * roteador do Next não existe. As funções são espiáveis pelos testes via `routerMock`.
 */
export const routerMock = {
  push: (_href: string) => undefined as void,
  replace: (_href: string) => undefined as void,
  refresh: () => undefined as void,
  back: () => undefined as void,
  forward: () => undefined as void,
  prefetch: (_href: string) => undefined as void,
};

export function useRouter() {
  return routerMock;
}

export function usePathname(): string {
  return "/";
}

export function useSearchParams(): URLSearchParams {
  return new URLSearchParams();
}

export function redirect(url: string): never {
  throw new Error(`NEXT_REDIRECT:${url}`);
}

export function notFound(): never {
  throw new Error("NEXT_NOT_FOUND");
}
