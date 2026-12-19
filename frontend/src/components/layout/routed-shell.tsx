"use client";

import { usePathname } from "next/navigation";

import { AppShell, type AppShellProps } from "./app-shell";

/** Liga o AppShell ao roteador do Next; o AppShell em si é puro (usado no Storybook). */
export function RoutedShell(props: Omit<AppShellProps, "pathname">) {
  const pathname = usePathname() ?? "/";
  return <AppShell {...props} pathname={pathname} />;
}
