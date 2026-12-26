import {
  Bell,
  Building2,
  BookOpen,
  CalendarDays,
  CalendarRange,
  DoorOpen,
  FileChartColumn,
  Fingerprint,
  FileUp,
  ClipboardList,
  Clock,
  GraduationCap,
  History,
  Home,
  Layers,
  LifeBuoy,
  Megaphone,
  MoreHorizontal,
  NotebookTabs,
  School,
  Settings,
  ShieldCheck,
  UserCog,
  Users,
  Wallet,
  type LucideIcon,
} from "lucide-react";

import type { NavIcon as NavIconName } from "@/lib/navigation";

const ICONS: Record<NavIconName, LucideIcon> = {
  home: Home,
  users: Users,
  clipboard: ClipboardList,
  graduation: GraduationCap,
  wallet: Wallet,
  megaphone: Megaphone,
  settings: Settings,
  calendar: CalendarDays,
  calendarRange: CalendarRange,
  book: BookOpen,
  bell: Bell,
  more: MoreHorizontal,
  building: Building2,
  layers: Layers,
  userCog: UserCog,
  shield: ShieldCheck,
  lifebuoy: LifeBuoy,
  history: History,
  door: DoorOpen,
  fileUp: FileUp,
  clock: Clock,
  school: School,
  notebook: NotebookTabs,
  privacy: Fingerprint,
  report: FileChartColumn,
};

export function NavIcon({ name, className }: { name: NavIconName; className?: string }) {
  const Icon = ICONS[name];
  return <Icon className={className} aria-hidden="true" />;
}
