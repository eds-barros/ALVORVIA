import { PageHeader } from "@/components/layout/page-header";
import type { SessionInfo } from "@/lib/server/session";

import { ChangePasswordCard, MfaCard, SessionsCard } from "./account-security";

/** "Minha conta" (backoffice e Console): dados, senha, MFA e sessões. */
export function AccountPage({ session }: { session: SessionInfo }) {
  return (
    <>
      <PageHeader title="Minha conta" description={session.user.email} />
      <div className="flex flex-col gap-6">
        <ChangePasswordCard />
        <MfaCard enabled={session.user.has_mfa} />
        <SessionsCard />
      </div>
    </>
  );
}
