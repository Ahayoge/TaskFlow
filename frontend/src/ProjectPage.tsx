import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { ApiError, request } from "./api";
import { ProjectPlan } from "./ProjectPlan";
import { ProjectReport } from "./ProjectReport";

export type Task = {
  id: string;
  title: string;
  hours: number;
  assignee: string;
  stage: string;
  depends_on: string[];
};
type Project = { id: string; title: string; tasks: Task[] };

export function ProjectPage({ projectId }: { projectId: string }) {
  const [project, setProject] = useState<Project | null>(null);
  const [revision, setRevision] = useState(0);
  const [editing, setEditing] = useState<Task | null>(null);
  const [formKey, setFormKey] = useState(0);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState<ApiError | null>(null);
  const [status, setStatus] = useState("");
  const path = `/${projectId}`;

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setError(null);
    setStatus("");
    try {
      await action();
    } catch (failure) {
      setError(failure instanceof ApiError ? failure : new ApiError("Не удалось связаться с сервером TaskFlow."));
    } finally {
      setBusy(false);
    }
  }

  async function load() {
    setProject(await (await request(path)).json());
  }

  useEffect(() => { void run(load); }, [projectId]);

  function selectTask(task: Task | null) {
    setEditing(task);
    setFormKey((key) => key + 1);
    setError(null);
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const values = new FormData(event.currentTarget);
    const title = String(values.get("title")).trim();
    if (!title) {
      setError(new ApiError("Введите название задачи."));
      return;
    }
    const body = {
      id: editing?.id ?? String(values.get("id")).trim(),
      title,
      hours: Number(values.get("hours")),
      stage: String(values.get("stage")).trim() || "general",
      assignee: String(values.get("assignee")).trim() || "unassigned",
      depends_on: values.getAll("depends_on").map(String),
    };
    await run(async () => {
      const endpoint = editing ? taskEndpoint(editing.id) : `${path}/tasks`;
      const response = await request(endpoint, {
        method: editing ? "PUT" : "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      setProject(await response.json());
      setRevision((value) => value + 1);
      selectTask(null);
      setStatus(editing ? "Изменения сохранены." : "Задача добавлена.");
    });
  }

  function taskEndpoint(id: string) {
    return `${path}/tasks?task_id=${encodeURIComponent(id)}`;
  }

  async function remove(task: Task) {
    if (!window.confirm(`Удалить задачу «${task.title}»?`)) return;
    await run(async () => {
      const response = await request(taskEndpoint(task.id), { method: "DELETE" });
      setProject(await response.json());
      setRevision((value) => value + 1);
      if (editing?.id === task.id) selectTask(null);
      setStatus("Задача удалена.");
    });
  }

  return (
    <>
      <header className="top"><div className="container brand"><span aria-hidden="true">Т</span>TaskFlow</div></header>
      <main className="container">
        <nav><a href="/">Все проекты</a></nav>
        <h1>{project?.title ?? "Проект"}</h1>
        <div aria-live="polite">
          {status && <p>{status}</p>}
          {error && <div className="error" role="alert">
            <p>{error.message}</p>
            {error.cycle.length > 0 && <p>Цепочка зависимостей: <strong>{error.cycle.join(" → ")}</strong></p>}
          </div>}
        </div>
        {project === null && (busy
          ? <p role="status">Загружаем проект…</p>
          : <button onClick={() => void run(load)}>Повторить загрузку</button>)}
        {project && <>
          <ProjectPlan projectId={project.id} tasks={project.tasks} />
          <ProjectReport projectId={project.id} revision={revision} />
          <section aria-labelledby="task-list">
            <h2 id="task-list">Задачи</h2>
            {project.tasks.length === 0 && <p>Задач пока нет.</p>}
            <ul className="projects">
              {project.tasks.map((task) => <li key={task.id}>
                <div>
                  <h3>{task.title}</h3>
                  <p>{task.id} · {task.hours} ч · {task.assignee} · {task.stage}</p>
                  {task.depends_on.length > 0 && <p>Зависит от: {task.depends_on.join(", ")}</p>}
                </div>
                <div className="actions">
                  <button disabled={busy} onClick={() => {
                    selectTask(task);
                    document.getElementById("task-form")?.focus();
                  }}>Редактировать</button>
                  <button className="danger" disabled={busy} onClick={() => void remove(task)}>Удалить</button>
                </div>
              </li>)}
            </ul>
          </section>
          <section className="panel" id="task-form" tabIndex={-1} aria-labelledby="form-title">
            <h2 id="form-title">{editing ? `Редактировать задачу ${editing.id}` : "Новая задача"}</h2>
            <form key={formKey} onSubmit={save}>
              <fieldset disabled={busy}>
                <div className="task-fields">
                  <label>ID задачи<input name="id" required readOnly={editing !== null} defaultValue={editing?.id} /></label>
                  <label>Название<input name="title" required defaultValue={editing?.title} /></label>
                  <label>Оценка в часах<input name="hours" type="number" min="0" step="any" required defaultValue={editing?.hours} /></label>
                  <label>Исполнитель<input name="assignee" defaultValue={editing?.assignee} /></label>
                  <label>Этап<input name="stage" defaultValue={editing?.stage} /></label>
                </div>
                <fieldset className="dependencies">
                  <legend>Зависимости</legend>
                  {project.tasks.filter((task) => task.id !== editing?.id).map((task) => (
                    <label key={task.id}>
                      <input name="depends_on" type="checkbox" value={task.id} defaultChecked={editing?.depends_on.includes(task.id)} />
                      {task.title} ({task.id})
                    </label>
                  ))}
                  {project.tasks.length <= (editing ? 1 : 0) && <p>Нет других задач.</p>}
                </fieldset>
                <div className="actions">
                  <button className="primary">{editing ? "Сохранить" : "Добавить задачу"}</button>
                  {editing && <button type="button" onClick={() => selectTask(null)}>Отменить</button>}
                </div>
              </fieldset>
            </form>
          </section>
        </>}
      </main>
    </>
  );
}
