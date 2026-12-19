import { afterEach, describe, expect, it, vi } from "vitest";

import {
  ageOn,
  browserDownloadUrl,
  DOCUMENT_KINDS,
  formatBytes,
  formatCep,
  formatCpf,
  formatPhone,
  labelOf,
  pendingLabel,
  rolesLabel,
  uploadForm,
} from "@/lib/people";
import { jsonResponse } from "@/test/jwt";

afterEach(() => vi.unstubAllGlobals());

describe("people utils", () => {
  it("formats documents and contacts", () => {
    expect(formatCpf("52998224725")).toBe("529.982.247-25");
    expect(formatCpf("*********25")).toBe("*********25");
    expect(formatCpf(null)).toBe("—");
    expect(formatCep("01310100")).toBe("01310-100");
    expect(formatCep("123")).toBe("123");
    expect(formatPhone("11988887777")).toBe("(11) 98888-7777");
    expect(formatPhone("1133334444")).toBe("(11) 3333-4444");
    expect(formatPhone("123")).toBe("123");
    expect(formatBytes(500)).toBe("500 B");
    expect(formatBytes(2048)).toBe("2 KB");
    expect(formatBytes(3 * 1024 * 1024)).toBe("3.0 MB");
  });

  it("labels roles, options and pending items", () => {
    expect(rolesLabel(["student", "guardian"])).toBe("Aluno, Responsável");
    expect(rolesLabel([])).toBe("Sem papel");
    expect(labelOf(DOCUMENT_KINDS, "rg")).toBe("RG");
    expect(labelOf(DOCUMENT_KINDS, "x")).toBe("x");
    expect(labelOf(DOCUMENT_KINDS, null)).toBe("—");
    expect(pendingLabel("legal_guardian_missing")).toMatch(/responsável legal/);
    expect(pendingLabel("other")).toBe("other");
  });

  it("computes age on a reference date", () => {
    expect(ageOn("2008-06-15", new Date(2026, 5, 14))).toBe(17);
    expect(ageOn("2008-06-15", new Date(2026, 5, 15))).toBe(18);
    expect(ageOn("2008-06-15", new Date(2026, 4, 30))).toBe(17);
  });

  it("maps API download URLs through the BFF", () => {
    expect(browserDownloadUrl("/api/v1/documents/files/abc/")).toBe(
      "/api/bff/documents/files/abc/",
    );
    expect(browserDownloadUrl("https://bucket.s3.amazonaws.com/x")).toBe(
      "https://bucket.s3.amazonaws.com/x",
    );
  });

  it("uploads multipart forms and reports network errors", async () => {
    const fetchMock = vi.fn(async () => jsonResponse({ id: "d1" }, 201));
    vi.stubGlobal("fetch", fetchMock);
    const form = new FormData();
    form.set("kind", "rg");
    const ok = await uploadForm("POST", "/people/p1/documents/", form);
    expect(ok).toEqual({ ok: true, status: 201, data: { id: "d1" } });
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/bff/people/p1/documents",
      expect.objectContaining({ method: "POST", body: form }),
    );
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => Promise.reject(new Error("offline"))),
    );
    const failed = await uploadForm("PUT", "people/p1/photo", form);
    expect(failed.ok).toBe(false);
  });
});
