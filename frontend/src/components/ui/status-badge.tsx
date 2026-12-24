import { AlertTriangle, CheckCircle2, Info, XCircle, type LucideIcon } from "lucide-react";

import { cn } from "@/lib/utils";

export type StatusTone = "success" | "warning" | "danger" | "info" | "neutral";

const TONES: Record<StatusTone, { className: string; icon: LucideIcon | null }> = {
  success: { className: "bg-success-surface text-success border-success/30", icon: CheckCircle2 },
  warning: { className: "bg-warning-surface text-warning border-warning/30", icon: AlertTriangle },
  danger: { className: "bg-danger-surface text-danger border-danger/30", icon: XCircle },
  info: { className: "bg-info-surface text-info border-info/30", icon: Info },
  neutral: { className: "bg-surface-muted text-text-muted border-border", icon: null },
};

export interface StatusBadgeProps {
  tone: StatusTone;
  /** Texto obrigatório: o status nunca depende apenas de cor (design system §6). */
  children: string;
  className?: string;
}

export function StatusBadge({ tone, children, className }: StatusBadgeProps) {
  const { className: toneClass, icon: Icon } = TONES[tone];
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-sm border px-2 py-0.5 text-xs font-medium",
        toneClass,
        className,
      )}
    >
      {Icon ? <Icon className="size-3.5 shrink-0" aria-hidden="true" /> : null}
      {children}
    </span>
  );
}
