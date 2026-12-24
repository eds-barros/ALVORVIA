import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";

/** Justificativa auditada de quem corrige o diário em exceção. */
export function ReasonField({
  id,
  value,
  onChange,
  label = "Justificativa da correção",
  hint = "Você está corrigindo o diário em exceção. O texto fica na auditoria.",
}: {
  id: string;
  value: string;
  onChange: (value: string) => void;
  label?: string;
  hint?: string;
}) {
  return (
    <Field id={id} label={label} hint={hint}>
      {(c) => (
        <Input
          {...c}
          value={value}
          maxLength={1000}
          autoComplete="off"
          onChange={(e) => onChange(e.target.value)}
        />
      )}
    </Field>
  );
}
