import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { examDay, examsByDay, examTime, type PortalExam } from "@/lib/exams";

function ExamDays({ exams, today }: { exams: readonly PortalExam[]; today: string }) {
  return (
    <ul className="divide-border divide-y text-sm">
      {examsByDay(exams).map((day) => (
        <li key={day.date} className="py-3 first:pt-0 last:pb-0">
          <p className="font-bold">{examDay(day.date, today)}</p>
          <ul className="mt-1 flex flex-col gap-2">
            {day.exams.map((e) => (
              <li key={e.id}>
                <span className="font-medium">{e.subject_name}</span>
                <span className="text-text-muted">
                  , {e.name}, {examTime(e.start_time)}
                </span>
                {e.content ? (
                  <span className="mt-0.5 block whitespace-pre-line">Matéria: {e.content}</span>
                ) : null}
              </li>
            ))}
          </ul>
        </li>
      ))}
    </ul>
  );
}

/** Calendário de provas do aluno, para ele e para a família (RF-POR-002, HU-ACA-007). */
export function PortalExams({ exams, today }: { exams: readonly PortalExam[]; today: string }) {
  const upcoming = exams.filter((e) => e.date >= today);
  const past = exams.filter((e) => e.date < today).reverse();
  return (
    <Card>
      <CardHeader>
        <CardTitle>Calendário de provas</CardTitle>
        {upcoming.length === 0 ? (
          <CardDescription>Nenhuma prova marcada por enquanto.</CardDescription>
        ) : null}
      </CardHeader>
      {exams.length > 0 ? (
        <CardContent className="flex flex-col gap-4">
          {upcoming.length > 0 ? <ExamDays exams={upcoming} today={today} /> : null}
          {past.length > 0 ? (
            <details>
              <summary className="text-link cursor-pointer text-sm font-medium">
                Provas anteriores ({past.length})
              </summary>
              <div className="mt-3">
                <ExamDays exams={past} today={today} />
              </div>
            </details>
          ) : null}
        </CardContent>
      ) : null}
    </Card>
  );
}
