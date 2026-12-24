import * as React from "react";

import { cn } from "@/lib/utils";

export type SelectProps = React.SelectHTMLAttributes<HTMLSelectElement>;

/** `select` nativo com o estilo do design system (acessível e adequado ao celular). */
export function Select({ className, children, ...props }: SelectProps) {
  return (
    <select
      className={cn(
        "border-text-muted/75 bg-surface text-text h-10 w-full rounded-md border px-3 text-base",
        "disabled:bg-surface-muted disabled:cursor-not-allowed",
        "aria-[invalid=true]:border-danger",
        className,
      )}
      {...props}
    >
      {children}
    </select>
  );
}
