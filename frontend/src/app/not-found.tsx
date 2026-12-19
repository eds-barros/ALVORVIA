import { SearchX } from "lucide-react";

import { StatusPage } from "@/components/layout/status-page";

export default function NotFound() {
  return (
    <StatusPage icon={SearchX} title="Página não encontrada">
      Confira o endereço digitado. Se você chegou aqui por um link, ele pode ter expirado.
    </StatusPage>
  );
}
