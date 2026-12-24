import type { MetadataRoute } from "next";

/** Manifest da PWA do portal (RNF-USA-02, ADR-0019). Nome genérico: o mesmo app serve a todas as instituições. */
export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "ALVORVIA Portal",
    short_name: "ALVORVIA",
    description: "Portal do aluno e do responsável",
    start_url: "/portal",
    scope: "/",
    display: "standalone",
    background_color: "#ffffff",
    theme_color: "#1f5b4a",
    lang: "pt-BR",
    icons: [
      { src: "/icons/icon.svg", sizes: "any", type: "image/svg+xml", purpose: "any" },
      { src: "/icons/maskable.svg", sizes: "any", type: "image/svg+xml", purpose: "maskable" },
    ],
  };
}
