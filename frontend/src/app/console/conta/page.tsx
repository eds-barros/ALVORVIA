import type { Metadata } from "next";

import { AccountPage } from "@/components/auth/account-page";
import { getSessionInfo } from "@/lib/server/session";

export const metadata: Metadata = { title: "Minha conta" };

export default async function ConsoleAccountPage() {
  return <AccountPage session={await getSessionInfo()} />;
}
