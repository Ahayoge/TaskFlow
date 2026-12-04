export class ApiError extends Error {
  constructor(message: string, readonly cycle: string[] = []) {
    super(message);
  }
}

export async function request(path = "", options?: RequestInit): Promise<Response> {
  const response = await fetch(`/api/projects${path}`, options);
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new ApiError(
      typeof body?.detail === "string" ? body.detail : `Запрос не выполнен (HTTP ${response.status}).`,
      Array.isArray(body?.cycle) ? body.cycle : [],
    );
  }
  return response;
}
