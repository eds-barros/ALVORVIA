import * as React from "react";

import { cn } from "@/lib/utils";

export type InputProps = React.InputHTMLAttributes<HTMLInputElement>;

export function Input({ className, type = "text", ...props }: InputProps) {
  return (
    <input
      type={type}
      className={cn(
        "border-text-muted/75 bg-surface text-text placeholder:text-text-muted h-10 w-full rounded-md border px-3 text-base",
        "disabled:bg-surface-muted disabled:cursor-not-allowed",
        "aria-[invalid=true]:border-danger",
        className,
      )}
      {...props}
    />
  );
}
