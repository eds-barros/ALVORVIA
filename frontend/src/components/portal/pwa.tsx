"use client";

import { WifiOff } from "lucide-react";
import { useEffect, useSyncExternalStore } from "react";

function subscribeOnline(callback: () => void) {
  window.addEventListener("online", callback);
  window.addEventListener("offline", callback);
  return () => {
    window.removeEventListener("online", callback);
    window.removeEventListener("offline", callback);
  };
}

/** Registra o service worker do portal (ADR-0019). Falhas não afetam o uso: só perde o offline e o push. */
export function ServiceWorkerRegistrar() {
  useEffect(() => {
    if (!("serviceWorker" in navigator)) return;
    navigator.serviceWorker.register("/sw.js", { scope: "/" }).catch(() => undefined);
  }, []);
  return null;
}

/** Faixa exibida sem conexão (ADR-0019: nada é guardado no aparelho). */
export function OfflineBanner() {
  const online = useSyncExternalStore(
    subscribeOnline,
    () => navigator.onLine,
    () => true,
  );
  if (online) return null;
  return (
    <div
      role="status"
      className="border-warning bg-warning-surface text-text flex items-center gap-2 border-b px-4 py-2 text-sm"
    >
      <WifiOff aria-hidden="true" className="size-4" />
      Sem conexão. Os dados aparecem quando a internet voltar.
    </div>
  );
}
