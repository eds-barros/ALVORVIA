"use client";

import * as Popover from "@radix-ui/react-popover";
import { Check, Palette } from "lucide-react";
import { useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { BRAND_PRESETS, brandVars, DEFAULT_BRAND, parseHexColor, usableBrand } from "@/lib/brand";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";

import { LogoField } from "./logo-field";

const PARAMETER = "institution/parameters/appearance.brand_color";

function applyBrand(color: string) {
  for (const [name, value] of Object.entries(brandVars(color))) {
    document.documentElement.style.setProperty(name, value);
  }
}

/**
 * Cor da escola (HU-PLT-004): cores prontas ou qualquer outra, com prévia na própria tela. A
 * escolha só vale para todos depois de salvar; fechar sem salvar desfaz a prévia.
 */
export function BrandMenu({
  current,
  logoUrl = null,
}: {
  current: string | null;
  logoUrl?: string | null;
}) {
  const saved = current ?? DEFAULT_BRAND.primary;
  const [open, setOpen] = useState(false);
  const [color, setColor] = useState(saved);
  const { run, pending, error, setError } = useAction();

  const usable = usableBrand(color);
  const adjusted = usable !== null && parseHexColor(color) !== null && usable.primary !== color;

  function choose(next: string) {
    const value = next.trim().toLowerCase();
    setColor(value);
    if (usableBrand(value)) applyBrand(value);
  }

  function onOpenChange(next: boolean) {
    setOpen(next);
    setColor(saved);
    setError(null);
    if (!next) applyBrand(saved);
  }

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!usable) return;
    // A cor padrão volta a ser "sem escolha", para acompanhar o ALVORVIA se ela mudar.
    const isDefault = usable.primary === DEFAULT_BRAND.primary;
    const result = await run(() =>
      isDefault ? bff("DELETE", PARAMETER) : bff("PUT", PARAMETER, { value: usable.primary }),
    );
    if (result.ok) setOpen(false);
  }

  return (
    <Popover.Root open={open} onOpenChange={onOpenChange}>
      <Popover.Trigger
        aria-label="Cor e logotipo"
        title="Cor e logotipo"
        className="state-layer inline-flex size-10 items-center justify-center rounded-full"
      >
        <Palette className="size-5" aria-hidden="true" />
      </Popover.Trigger>
      <Popover.Portal>
        <Popover.Content
          align="end"
          sideOffset={4}
          collisionPadding={8}
          aria-label="Cor e logotipo"
          className="bg-surface-container text-text shadow-2 z-50 flex max-h-[var(--radix-popover-content-available-height)] w-80 max-w-[calc(100vw-1rem)] flex-col gap-4 overflow-y-auto rounded-lg p-4"
        >
          <LogoField logoUrl={logoUrl} />
          <form
            onSubmit={onSubmit}
            noValidate
            className="border-border flex flex-col gap-4 border-t pt-4"
          >
            <div>
              <p className="font-bold">Cor da escola</p>
              <p className="text-text-muted text-sm">
                Vale para todos: equipe, portal e tela de entrada.
              </p>
            </div>
            <div role="group" aria-label="Cores prontas" className="grid grid-cols-5 gap-2">
              {BRAND_PRESETS.map((preset) => {
                const selected = preset.color === color;
                return (
                  <button
                    key={preset.color}
                    type="button"
                    aria-label={preset.name}
                    aria-pressed={selected}
                    title={preset.name}
                    onClick={() => choose(preset.color)}
                    style={{
                      backgroundColor: preset.color,
                      color: usableBrand(preset.color)?.foreground,
                    }}
                    className="border-outline flex h-11 items-center justify-center rounded-full border"
                  >
                    {selected ? <Check className="size-5" aria-hidden="true" /> : null}
                  </button>
                );
              })}
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="brand-hex">Outra cor</Label>
              <div className="flex gap-2">
                <input
                  type="color"
                  aria-label="Escolher na paleta"
                  value={parseHexColor(color) && color.length === 7 ? color : saved}
                  onChange={(event) => choose(event.target.value)}
                  className="border-outline bg-surface h-10 w-14 shrink-0 cursor-pointer rounded-full border p-1"
                />
                <Input
                  id="brand-hex"
                  value={color}
                  maxLength={7}
                  spellCheck={false}
                  autoComplete="off"
                  aria-invalid={usable === null}
                  aria-describedby="brand-hint"
                  onChange={(event) => choose(event.target.value)}
                />
              </div>
              <p id="brand-hint" aria-live="polite" className="text-text-muted text-sm">
                {usable === null
                  ? "Digite a cor no formato #1f5b4a."
                  : adjusted
                    ? `Para o texto ficar legível, usaremos o tom ${usable.primary}.`
                    : "Clique no quadro para abrir a paleta ou digite o código."}
              </p>
            </div>
            {error ? (
              <InlineAlert tone="danger" title="Não foi possível salvar">
                {error.detail}
              </InlineAlert>
            ) : null}
            <div className="flex justify-end gap-2">
              <Button variant="ghost" onClick={() => onOpenChange(false)}>
                Cancelar
              </Button>
              <Button type="submit" loading={pending} disabled={usable === null}>
                Salvar cor
              </Button>
            </div>
          </form>
        </Popover.Content>
      </Popover.Portal>
    </Popover.Root>
  );
}
