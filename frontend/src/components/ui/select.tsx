import * as React from "react";

import { cn } from "@/lib/utils";

export type SelectProps = React.SelectHTMLAttributes<HTMLSelectElement>;

/** `select` nativo com o estilo do design system (acessível e adequado ao celular). */
export function Select({ className, children, ...props }: SelectProps) {
  return (
    <select
      className={cn(
        "border-outline text-text hover:border-text focus-visible:border-link select-chevron h-10 w-full rounded-full border pr-10 pl-4 text-base focus-visible:outline-offset-[-1px]",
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
