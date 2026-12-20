"use client";

import { Bell, BellOff } from "lucide-react";
import { useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { bff } from "@/lib/client/bff";
import { vapidKeyBytes } from "@/lib/portal";

type State = "loading" | "unsupported" | "disabled" | "denied" | "off" | "on";

const MESSAGES: Record<Exclude<State, "on" | "off" | "loading">, string> = {
  unsupported:
    "Este navegador não recebe notificações. No iPhone, instale o portal na tela inicial.",
  disabled: "As notificações no celular ainda não estão disponíveis nesta instituição.",
  denied: "As notificações foram bloqueadas no navegador. Libere nas configurações do site.",
};

function supported(): boolean {
  return (
    typeof window !== "undefined" &&
    "serviceWorker" in navigator &&
    "PushManager" in window &&
    "Notification" in window
  );
}

/** Ativa ou desativa as notificações push neste aparelho (RF-COM-002). */
export function PushToggle() {
  const [state, setState] = useState<State>("loading");
  const [publicKey, setPublicKey] = useState("");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    async function load() {
      if (!supported()) return setState("unsupported");
      const config = await bff<{ enabled: boolean; public_key: string }>(
        "GET",
        "communication/push/config",
      );
      if (!active) return;
      if (!config.ok || !config.data.enabled) return setState("disabled");
      setPublicKey(config.data.public_key);
      if (Notification.permission === "denied") return setState("denied");
      const registration = await navigator.serviceWorker.ready;
      const existing = await registration.pushManager.getSubscription();
      if (active) setState(existing ? "on" : "off");
    }
    void load();
    return () => {
      active = false;
    };
  }, []);

  async function enable() {
    setError(null);
    const permission = await Notification.requestPermission();
    if (permission !== "granted") return setState(permission === "denied" ? "denied" : "off");
    const registration = await navigator.serviceWorker.ready;
    const subscription = await registration.pushManager.subscribe({
      userVisibleOnly: true,
      applicationServerKey: vapidKeyBytes(publicKey),
    });
    const result = await bff("POST", "communication/push/subscriptions", subscription.toJSON());
    if (result.ok) return setState("on");
    await subscription.unsubscribe();
    setError(result.error.detail);
  }

  async function disable() {
    setError(null);
    const registration = await navigator.serviceWorker.ready;
    const subscription = await registration.pushManager.getSubscription();
    if (subscription) {
      await bff("DELETE", "communication/push/subscriptions", { endpoint: subscription.endpoint });
      await subscription.unsubscribe();
    }
    setState("off");
  }

  if (state === "loading") return null;
  return (
    <div className="flex flex-col items-start gap-2">
      {state === "on" || state === "off" ? (
        state === "on" ? (
          <Button variant="secondary" onClick={disable}>
            <BellOff aria-hidden="true" />
            Desativar notificações neste aparelho
          </Button>
        ) : (
          <Button onClick={enable}>
            <Bell aria-hidden="true" />
            Ativar notificações neste aparelho
          </Button>
        )
      ) : (
        <p className="text-text-muted text-sm">{MESSAGES[state]}</p>
      )}
      {error ? (
        <p role="alert" className="text-danger text-sm">
          {error}
        </p>
      ) : null}
    </div>
  );
}
