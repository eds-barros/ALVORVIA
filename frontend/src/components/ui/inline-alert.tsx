import { AlertTriangle, CheckCircle2, Info, XCircle } from "lucide-react";
import * as React from "react";

import { cn } from "@/lib/utils";

export type AlertTone = "info" | "success" | "warning" | "danger";

const STYLES: Record<AlertTone, { className: string; Icon: typeof Info }> = {
  info: { className: "border-info/40 bg-info-surface text-info", Icon: Info },
  success: { className: "border-success/40 bg-success-surface text-success", Icon: CheckCircle2 },
  warning: { className: "border-warning/40 bg-warning-surface text-warning", Icon: AlertTriangle },
  danger: { className: "border-danger/40 bg-danger-surface text-danger", Icon: XCircle },
};

export interface InlineAlertProps {
  tone: AlertTone;
  title: string;
  children?: React.ReactNode;
  /** Ação de recuperação, ex.: botão "Tentar novamente" (estado de erro de rede, §5). */
  action?: React.ReactNode;
  className?: string;
}

/**
 * Alerta persistente para erro e aviso. Erros usam `role="alert"` (anúncio imediato);
 * os demais, `role="status"`.
 */
export function InlineAlert({ tone, title, children, action, className }: InlineAlertProps) {
  const { className: toneClass, Icon } = STYLES[tone];
  return (
    <div
      role={tone === "danger" ? "alert" : "status"}
      className={cn("flex gap-3 rounded-md border p-4", toneClass, className)}
    >
      <Icon className="mt-0.5 size-5 shrink-0" aria-hidden="true" />
      <div className="flex flex-1 flex-col gap-1">
        <p className="font-semibold">{title}</p>
        {children ? <div className="text-text text-sm">{children}</div> : null}
        {action ? <div className="mt-2">{action}</div> : null}
      </div>
    </div>
  );
}
