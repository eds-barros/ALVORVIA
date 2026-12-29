import type { Metadata } from "next";

import { MyRequests } from "@/components/supplies/my-requests";
import type { SearchParams } from "@/lib/server/params";
import { MY_REQUESTS } from "@/lib/supplies";

export const metadata: Metadata = { title: "Pedir material" };

export default function MyRequestsPage(props: { searchParams: Promise<SearchParams> }) {
  return <MyRequests {...props} path={MY_REQUESTS} />;
}
