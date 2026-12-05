import { useEffect, useState } from "react";
import { request } from "./api";

type Row = { group: string; tasks: number; hours: number };
type Report = { assignees: Row[]; stages: Row[]; waves: Row[] };
type Result = { report: Report } | { error: string };
const groups = [
  ["assignees", "По исполнителям", "Исполнитель"],
  ["stages", "По этапам", "Этап"],
  ["waves", "По волнам", "Волна"],
] as const;
const number = new Intl.NumberFormat("ru", { maximumSignificantDigits: 8 });

export function ProjectReport({ projectId, revision }: { projectId: string; revision: number }) {
  const [result, setResult] = useState<Result | null>(null);
  const [attempt, setAttempt] = useState(0);
  const endpoint = `/${projectId}/report`;

  useEffect(() => {
    const controller = new AbortController();
    setResult(null);
    void request(endpoint, { signal: controller.signal })
      .then(async (response) => {
        const report: Report = await response.json();
        if (!controller.signal.aborted) setResult({ report });
      })
      .catch((failure: unknown) => {
        if (!controller.signal.aborted) {
          setResult({ error: failure instanceof Error ? failure.message : "Не удалось загрузить отчёт." });
        }
      });
    return () => controller.abort();
  }, [endpoint, attempt, revision]);

  return (
    <details className="panel project-plan">
      <summary>Отчёт по нагрузке</summary>
      {!result ? <p role="status">Загружаем отчёт…</p>
        : "error" in result ? <p role="alert">{result.error}{" "}
          <button onClick={() => { setResult(null); setAttempt((value) => value + 1); }}>Повторить</button>
        </p>
        : <div className="plan-content">
          <p><a className="button" href={`/api/projects${endpoint}.csv`}>Скачать CSV</a></p>
          {result.report.waves.length === 0 ? <p>Добавьте задачи, чтобы рассчитать нагрузку.</p>
            : groups.map(([key, title, column]) => (
              <div className="chart-scroll report-table" key={key}>
                <table className="gantt">
                  <caption>{title}</caption>
                  <thead><tr><th scope="col">{column}</th><th scope="col">Задач</th><th scope="col">Часов</th></tr></thead>
                  <tbody>{result.report[key].map((row) => (
                    <tr key={row.group}>
                      <th scope="row">{row.group}</th><td>{row.tasks}</td><td>{number.format(row.hours)}</td>
                    </tr>
                  ))}</tbody>
                </table>
              </div>
            ))}
        </div>}
    </details>
  );
}
