import { useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";
import { createRoot } from "react-dom/client";
import "./style.css";

type Project = { id: string; title: string };

async function request(path = "", options?: RequestInit): Promise<Response> {
  const response = await fetch(`/api/projects${path}`, options);
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new Error(typeof body?.detail === "string"
      ? body.detail
      : `Запрос не выполнен (HTTP ${response.status}).`);
  }
  return response;
}

function App() {
  const [projects, setProjects] = useState<Project[] | null>(null);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState("");
  const [status, setStatus] = useState("");
  const [title, setTitle] = useState("");
  const upload = useRef<HTMLInputElement>(null);

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setError("");
    setStatus("");
    try {
      await action();
    } catch (failure) {
      setError(failure instanceof TypeError
        ? "Не удалось связаться с сервером TaskFlow."
        : failure instanceof Error ? failure.message : "Не удалось выполнить действие.");
    } finally {
      setBusy(false);
    }
  }

  async function load() {
    const response = await request();
    setProjects(await response.json());
  }

  useEffect(() => { void run(load); }, []);

  async function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const name = title.trim();
    if (!name) return;
    await run(async () => {
      const response = await request("", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ title: name }),
      });
      const project: Project = await response.json();
      setProjects((previous) => [...(previous ?? []), project]);
      setTitle("");
      setStatus("Проект создан.");
    });
  }

  async function importProject(file: File) {
    await run(async () => {
      const response = await request("/import", {
        method: "POST",
        headers: { "Content-Type": "text/plain; charset=utf-8" },
        body: await file.text(),
      });
      const project: Project = await response.json();
      setProjects((previous) => [...(previous ?? []), project]);
      setStatus("Проект импортирован.");
    });
  }

  async function remove(project: Project) {
    if (!window.confirm(`Удалить проект «${project.title}» вместе с его задачами?`)) return;
    await run(async () => {
      await request(`/${project.id}`, { method: "DELETE" });
      setProjects((previous) => previous?.filter(({ id }) => id !== project.id) ?? []);
      setStatus("Проект удалён.");
    });
  }

  return (
    <>
      <header className="top"><div className="container brand"><span aria-hidden="true">Т</span>TaskFlow</div></header>
      <main className="container">
        <h1>Проекты</h1>
        <section className="panel" aria-label="Добавить проект">
          <form onSubmit={create}>
            <label htmlFor="title">Название проекта</label>
            <div className="actions">
              <input id="title" value={title} onChange={(event) => setTitle(event.target.value)} disabled={busy} required />
              <button className="primary" disabled={busy || !title.trim()}>Создать проект</button>
              <button type="button" disabled={busy} onClick={() => upload.current?.click()}>Импорт TOML</button>
              <input hidden ref={upload} type="file" accept=".toml" onChange={(event) => {
                const file = event.target.files?.[0];
                event.target.value = "";
                if (file) void importProject(file);
              }} />
            </div>
          </form>
        </section>
        {error && <p className="error" role="alert">{error}</p>}
        {status && <p role="status">{status}</p>}
        {projects === null
          ? busy ? <p role="status">Загружаем проекты…</p>
            : <button onClick={() => void run(load)}>Повторить загрузку</button>
          : projects.length === 0
            ? <div className="empty"><h2>Проектов пока нет</h2><p>Создайте проект или импортируйте файл TOML.</p></div>
            : <ul className="projects">
              {projects.map((project) => (
                <li key={project.id}>
                  <h2>{project.title}</h2>
                  <div className="actions">
                    <a className="button" href={`/api/projects/${project.id}/export`}>Скачать TOML</a>
                    <button className="danger" disabled={busy} onClick={() => void remove(project)}>Удалить</button>
                  </div>
                </li>
              ))}
            </ul>}
      </main>
    </>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
