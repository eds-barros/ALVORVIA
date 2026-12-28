import type { Metadata } from "next";

import { OccurrenceListPage } from "@/components/pedagogical/occurrence-pages";
import { TEACHER_OCCURRENCES } from "@/lib/occurrences";
import type { SearchParams } from "@/lib/server/params";

export const metadata: Metadata = { title: "Ocorrências" };

export default function Page(props: { searchParams: Promise<SearchParams> }) {
  return <OccurrenceListPage {...props} base={TEACHER_OCCURRENCES} />;
}
