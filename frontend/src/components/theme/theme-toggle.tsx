"use client";

import * as DropdownMenu from "@radix-ui/react-dropdown-menu";
import { Check, Monitor, Moon, Sun } from "lucide-react";

import type { Theme } from "@/lib/theme";
import { cn } from "@/lib/utils";

import { useTheme } from "./theme-provider";

interface ThemeOption {
  value: Theme;
  label: string;
  Icon: typeof Sun;
}

const SYSTEM_OPTION: ThemeOption = {
  value: "system",
  label: "Automático (sistema)",
  Icon: Monitor,
};

const OPTIONS: readonly ThemeOption[] = [
  { value: "light", label: "Claro", Icon: Sun },
  { value: "dark", label: "Escuro", Icon: Moon },
  SYSTEM_OPTION,
];

/** Seletor de tema no cabeçalho: claro, escuro ou o do sistema operacional. */
export function ThemeToggle({ className }: { className?: string }) {
  const { theme, setTheme } = useTheme();
  const current = OPTIONS.find((option) => option.value === theme) ?? SYSTEM_OPTION;
  const CurrentIcon = current.Icon;
  return (
    <DropdownMenu.Root>
      <DropdownMenu.Trigger
        aria-label={`Tema: ${current.label}`}
        className={cn(
          "state-layer inline-flex size-10 items-center justify-center rounded-full",
          className,
        )}
      >
        <CurrentIcon className="size-5" aria-hidden="true" />
      </DropdownMenu.Trigger>
      <DropdownMenu.Portal>
        <DropdownMenu.Content
          align="end"
          sideOffset={4}
          className="bg-surface-container shadow-2 z-50 min-w-52 rounded-sm py-2"
        >
          <DropdownMenu.Label className="text-text-muted px-3 py-1.5 text-xs font-medium">
            Tema
          </DropdownMenu.Label>
          <DropdownMenu.RadioGroup
            value={theme}
            onValueChange={(value) => setTheme(value as Theme)}
          >
            {OPTIONS.map(({ value, label, Icon }) => (
              <DropdownMenu.RadioItem
                key={value}
                value={value}
                className="text-text data-[highlighted]:bg-surface-highest flex h-12 cursor-pointer items-center gap-3 px-4 text-sm outline-none"
              >
                <Icon className="size-5" aria-hidden="true" />
                <span className="flex-1">{label}</span>
                <DropdownMenu.ItemIndicator>
                  <Check className="size-5" aria-hidden="true" />
                </DropdownMenu.ItemIndicator>
              </DropdownMenu.RadioItem>
            ))}
          </DropdownMenu.RadioGroup>
        </DropdownMenu.Content>
      </DropdownMenu.Portal>
    </DropdownMenu.Root>
  );
}
