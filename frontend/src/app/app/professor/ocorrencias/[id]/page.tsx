import type { Metadata } from "next";

import { OccurrenceDetailPage } from "@/components/pedagogical/occurrence-pages";
import { TEACHER_OCCURRENCES } from "@/lib/occurrences";

export const metadata: Metadata = { title: "Ocorrência" };

export default function Page(props: { params: Promise<{ id: string }> }) {
  return <OccurrenceDetailPage {...props} base={TEACHER_OCCURRENCES} />;
}
