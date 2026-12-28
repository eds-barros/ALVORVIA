import * as React from "react";

import { cn } from "@/lib/utils";

export type InputProps = React.InputHTMLAttributes<HTMLInputElement>;

export function Input({ className, type = "text", ...props }: InputProps) {
  return (
    <input
      type={type}
      className={cn(
        "border-outline text-text placeholder:text-text-muted hover:border-text focus-visible:border-link h-10 w-full rounded-full border bg-transparent px-4 text-base focus-visible:outline-offset-[-1px]",
        "disabled:bg-surface-muted disabled:cursor-not-allowed",
        "aria-[invalid=true]:border-danger",
        className,
      )}
      {...props}
    />
  );
}
