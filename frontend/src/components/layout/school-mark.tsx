import { SchoolLogo } from "@/components/theme/school-logo";
import { cn } from "@/lib/utils";

/** Topo do menu lateral: logotipo da escola ou, sem ele, o nome (só a inicial no menu recolhido). */
export function SchoolMark({
  name,
  logoUrl,
  collapsed = false,
}: {
  name: string;
  logoUrl?: string | null;
  collapsed?: boolean;
}) {
  return (
    <div
      className={cn(
        "flex shrink-0 items-center justify-center",
        collapsed ? "h-20 px-3" : "h-24 px-4",
      )}
    >
      {logoUrl ? (
        <SchoolLogo
          src={logoUrl}
          alt={name}
          className={collapsed ? "size-14 p-1" : "h-16 max-w-full p-2"}
        />
      ) : collapsed ? (
        <span
          aria-hidden="true"
          className="bg-secondary-container text-on-secondary-container flex size-11 items-center justify-center rounded-full text-lg font-medium"
        >
          {name.trim().charAt(0).toUpperCase()}
        </span>
      ) : (
        <p className="line-clamp-2 w-full px-4 text-lg font-medium">{name}</p>
      )}
    </div>
  );
}
