import { useEffect, useState } from "react";
import { request } from "./api";
import type { Task } from "./ProjectPage";

type Plan = {
  order: string[];
  waves: string[][];
  duration_hours: number;
  critical_path: string[];
};

const hours = new Intl.NumberFormat("ru", { maximumSignificantDigits: 8 });

export function ProjectPlan({ projectId, tasks }: { projectId: string; tasks: Task[] }) {
  const [result, setResult] = useState<{ tasks: Task[]; plan: Plan } | null>(null);
  const [failedTasks, setFailedTasks] = useState<Task[] | null>(null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    void request(`/${projectId}/plan`, { signal: controller.signal })
      .then(async (response) => {
        const plan: Plan = await response.json();
        if (!controller.signal.aborted) setResult({ tasks, plan });
      })
      .catch(() => { if (!controller.signal.aborted) setFailedTasks(tasks); });
    return () => controller.abort();
  }, [projectId, tasks, attempt]);

  return (
    <details className="panel project-plan">
      <summary>План проекта</summary>
      {failedTasks === tasks ? (
        <p role="alert">Не удалось загрузить план.{" "}
          <button onClick={() => { setFailedTasks(null); setAttempt((value) => value + 1); }}>Повторить</button>
        </p>
      ) : result?.tasks !== tasks ? <p role="status">Загружаем план…</p>
        : <PlanCharts plan={result.plan} tasks={tasks} />}
    </details>
  );
}

function PlanCharts({ plan, tasks }: { plan: Plan; tasks: Task[] }) {
  const byId = new Map(tasks.map((task) => [task.id, task]));
  const label = (id: string) => byId.get(id)?.title ?? id;
  const critical = new Set(plan.critical_path);
  const criticalNext = new Map(plan.critical_path.slice(1).map((id, i) => [plan.critical_path[i], id]));
  const timings = new Map<string, { start: number; end: number }>();
  for (const id of plan.order) {
    const task = byId.get(id);
    if (!task || task.depends_on.some((dependency) => !timings.has(dependency))) {
      return <p role="alert">Данные проекта изменились. Обновите страницу, чтобы увидеть план.</p>;
    }
    const start = task.depends_on.reduce((latest, dep) => Math.max(latest, timings.get(dep)!.end), 0);
    timings.set(id, { start, end: start + task.hours });
  }
  if (timings.size !== tasks.length) {
    return <p role="alert">Данные проекта изменились. Обновите страницу, чтобы увидеть план.</p>;
  }
  if (!tasks.length) return <p>Добавьте задачи, чтобы построить план.</p>;

  const points = new Map<string, { x: number; y: number }>();
  plan.waves.forEach((wave, column) => wave.forEach((id, row) => {
    points.set(id, { x: 16 + column * 208, y: 16 + row * 64 });
  }));
  const width = plan.waves.length * 208;
  const height = plan.waves.reduce((largest, wave) => Math.max(largest, wave.length), 0) * 64 + 16;
  const scale = plan.duration_hours || 1;

  return (
    <div className="plan-content">
      <p>Минимальный срок: <strong>{hours.format(plan.duration_hours)} ч</strong></p>
      <p>Критический путь: <strong className="critical-text">{plan.critical_path.map(label).join(" → ")}</strong></p>
      <h2>Волны задач</h2>
      <ol className="waves">
        {plan.waves.map((wave, index) => <li key={index}>{wave.map(label).join(", ")}</li>)}
      </ol>
      <h2>Граф зависимостей</h2>
      <p>Стрелка ведёт от зависимости к задаче. Критический путь выделен красным.</p>
      <div className="chart-scroll" tabIndex={0} role="region" aria-label="Граф зависимостей">
        <svg width={width} height={height} role="img" aria-label="Граф задач по волнам">
          <defs>
            <marker id="arrow" markerWidth="7" markerHeight="7" refX="6" refY="3" orient="auto">
              <path d="M0,0 L6,3 L0,6 Z" fill="context-stroke" />
            </marker>
          </defs>
          {tasks.flatMap((task) => {
            const to = points.get(task.id)!;
            return task.depends_on.map((dependency) => {
              const from = points.get(dependency)!;
              const mid = (from.x + 168 + to.x) / 2;
              return <path key={JSON.stringify([dependency, task.id])} fill="none"
                stroke={criticalNext.get(dependency) === task.id ? "#ad292f" : "#667895"}
                strokeWidth="2" markerEnd="url(#arrow)"
                d={`M${from.x + 168},${from.y + 20} C${mid},${from.y + 20} ${mid},${to.y + 20} ${to.x},${to.y + 20}`} />;
            });
          })}
          {plan.order.map((id) => {
            const { x, y } = points.get(id)!;
            const title = label(id);
            return <g key={id} transform={`translate(${x},${y})`}>
              <title>{title} ({id})</title>
              <rect width="168" height="40" rx="8" fill={critical.has(id) ? "#fdeced" : "#eaf0fa"} />
              <foreignObject x="10" y="9" width="148" height="26"><div className="graph-label">{title}</div></foreignObject>
            </g>;
          })}
        </svg>
      </div>
      <h2>Диаграмма Ганта</h2>
      <p>Отсчёт в часах от старта проекта. Ромб обозначает задачу нулевой длительности.</p>
      <div className="chart-scroll" tabIndex={0} role="region" aria-label="Диаграмма Ганта">
        <table className="gantt">
          <thead><tr><th scope="col">Задача</th><th scope="col">Начало — конец, ч</th><th scope="col">Шкала</th></tr></thead>
          <tbody>{plan.order.map((id) => {
            const { start, end } = timings.get(id)!;
            return <tr key={id}>
              <th scope="row">{label(id)}{critical.has(id) && <span className="critical-text"> · критическая</span>}</th>
              <td>{hours.format(start)} — {hours.format(end)}</td>
              <td><div className="gantt-track" aria-hidden="true">
                <span className={`gantt-bar${critical.has(id) ? " critical" : ""}${start === end ? " milestone" : ""}`}
                  style={{ left: `${start / scale * 100}%`, width: `${(end - start) / scale * 100}%` }} />
              </div></td>
            </tr>;
          })}</tbody>
        </table>
      </div>
    </div>
  );
}
