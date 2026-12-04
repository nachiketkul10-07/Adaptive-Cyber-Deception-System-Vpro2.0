import { env } from "@/lib/env";
import { ApiError, kindForStatus } from "@/lib/apiError";

interface RequestOptions {
  method?: "GET" | "POST" | "PATCH" | "PUT" | "DELETE";
  body?: unknown;
  signal?: AbortSignal;
}

let csrfToken: string | null = null;

async function csrfHeaders(path: string, method: string): Promise<Record<string, string>> {
  if (["GET", "HEAD", "OPTIONS"].includes(method.toUpperCase()) || path === "/auth/login") return {};
  if (!csrfToken) {
    const response = await fetch(`${env.apiBaseUrl}/auth/csrf`, { credentials: "include" });
    if (!response.ok) return {};
    const result = await response.json() as { csrf_token: string };
    csrfToken = result.csrf_token;
  }
  return csrfToken ? { "X-ADCS-CSRF": csrfToken } : {};
}

function rotateCsrfCache(path: string) {
  if (["/auth/login", "/auth/mfa/verify", "/auth/mfa/confirm", "/auth/logout", "/auth/change-password"].includes(path)) {
    csrfToken = null;
  }
}

async function parseErrorBody(res: Response): Promise<unknown> {
  try {
    return await res.clone().json();
  } catch {
    return undefined;
  }
}

function messageFromBody(body: unknown, fallback: string): string {
  if (body && typeof body === "object" && "detail" in body) {
    const detail = (body as { detail: unknown }).detail;
    if (typeof detail === "string") return detail;
  }
  return fallback;
}

/** API request. Supports JSON and multipart bodies while including the session cookie. */
export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  let res: Response;
  try {
    const method = options.method ?? "GET";
    const csrf = await csrfHeaders(path, method);
    const body = options.body instanceof FormData
      ? options.body
      : options.body
        ? JSON.stringify(options.body)
        : undefined;
    const isFormData = body instanceof FormData;
    res = await fetch(`${env.apiBaseUrl}${path}`, {
      method,
      credentials: "include",
      signal: options.signal,
      headers: { ...(options.body && !isFormData ? { "Content-Type": "application/json" } : {}), ...csrf },
      body,
    });
  } catch {
    throw new ApiError("network", "Could not reach the ADCS server. Check your connection.");
  }

  rotateCsrfCache(path);

  if (!res.ok) {
    const body = await parseErrorBody(res);
    throw new ApiError(kindForStatus(res.status), messageFromBody(body, res.statusText), res.status, body);
  }

  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

/** Raw request for endpoints returning binary content (e.g. /files/access). */
export async function apiRequestRaw(path: string, options: RequestOptions = {}): Promise<Response> {
  let res: Response;
  try {
    const method = options.method ?? "GET";
    const csrf = await csrfHeaders(path, method);
    res = await fetch(`${env.apiBaseUrl}${path}`, {
      method,
      credentials: "include",
      signal: options.signal,
      headers: { ...(options.body ? { "Content-Type": "application/json" } : {}), ...csrf },
      body: options.body ? JSON.stringify(options.body) : undefined,
    });
  } catch {
    throw new ApiError("network", "Could not reach the ADCS server. Check your connection.");
  }

  rotateCsrfCache(path);

  if (!res.ok) {
    const body = await parseErrorBody(res);
    throw new ApiError(kindForStatus(res.status), messageFromBody(body, res.statusText), res.status, body);
  }

  return res;
}
