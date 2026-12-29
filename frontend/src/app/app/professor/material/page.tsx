import type { Metadata } from "next";

import { MyRequests } from "@/components/supplies/my-requests";
import type { SearchParams } from "@/lib/server/params";
import { TEACHER_REQUESTS } from "@/lib/supplies";

export const metadata: Metadata = { title: "Pedir material" };

export default function TeacherRequestsPage(props: { searchParams: Promise<SearchParams> }) {
  return <MyRequests {...props} path={TEACHER_REQUESTS} />;
}
