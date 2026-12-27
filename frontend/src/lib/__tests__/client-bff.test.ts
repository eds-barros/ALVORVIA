import { afterEach, expect, it, vi } from "vitest";

import { bff } from "@/lib/client/bff";

afterEach(() => vi.unstubAllGlobals());

it("chama o BFF sem a barra final, que causaria um redirecionamento", async () => {
  const fetchMock = vi.fn(async (_url: string) => Response.json([]));
  vi.stubGlobal("fetch", fetchMock);
  for (const path of ["people/", "/people/?q=a/", "people/1/files", "people?next=/x/"]) {
    await bff("GET", path);
  }
  expect(fetchMock.mock.calls.map(([url]) => url)).toEqual([
    "/api/bff/people",
    "/api/bff/people?q=a/",
    "/api/bff/people/1/files",
    "/api/bff/people?next=/x/",
  ]);
});
