import { PackagePlus } from "lucide-react";

import { PageHeader } from "@/components/layout/page-header";
import { RequestDialog, RequestList } from "@/components/supplies/requests";
import { EmptyState } from "@/components/ui/empty-state";
import { Pagination } from "@/components/ui/pagination";
import { PAGE_SIZE, pageParam, pageQuery, type SearchParams } from "@/lib/server/params";
import {
  getTenantAccess,
  loadOrRedirect,
  requireModule,
  requirePermission,
} from "@/lib/server/session";
import {
  REQUEST_SUPPLIES,
  type SupplyRequestOptions,
  type SupplyRequestPage,
} from "@/lib/supplies";

/** Pedidos de quem está na sessão, na gestão (`/app/almoxarifado/pedidos`) e na área do professor. */
export async function MyRequests({
  searchParams,
  path,
}: {
  searchParams: Promise<SearchParams>;
  path: string;
}) {
  const [access, params] = await Promise.all([getTenantAccess(), searchParams]);
  requireModule(access, "supplies");
  requirePermission(access, REQUEST_SUPPLIES);
  const page = pageParam(params);
  const [data, options] = await Promise.all([
    loadOrRedirect<SupplyRequestPage>(`supplies/my-requests/${pageQuery({}, page)}`),
    loadOrRedirect<SupplyRequestOptions>("supplies/my-requests/options/"),
  ]);
  return (
    <>
      <PageHeader
        title="Pedir material"
        description="Seus pedidos ao almoxarifado e a situação de cada um."
        actions={<RequestDialog options={options} />}
      />
      {data.count === 0 ? (
        <EmptyState
          icon={PackagePlus}
          title="Você ainda não pediu material"
          description="Use o botão Pedir material para enviar o primeiro pedido."
        />
      ) : (
        <>
          <RequestList items={data.results} />
          <Pagination
            page={page}
            pageSize={PAGE_SIZE}
            total={data.count}
            href={(n) => `${path}${pageQuery({}, n)}`}
          />
        </>
      )}
    </>
  );
}
