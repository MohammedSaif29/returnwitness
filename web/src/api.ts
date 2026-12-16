import { replay } from "./recorded/replay";
import type { AppState, Finding, Memory, Note, ReturnCase, Step } from "./types";

async function call<T>(path: string, body?: unknown): Promise<T> {
  let reply: Response;
  try {
    reply = await fetch(`/api${path}`, body === undefined ? undefined : {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
  } catch {
    throw new Error("The app is not running. Start it with: python -m backend.api");
  }
  const data = await reply.json().catch(() => null);
  if (!reply.ok) throw new Error(data?.message ?? "That did not work. Check the text and try again.");
  return data as T;
}

/** True on the GitHub website, which replays a real run because it has no server. See vite.config.ts. */
export const recorded = import.meta.env.MODE === "recorded";

const server = {
  state: () => call<AppState>("/state"),
  check: (id: string, useMemory: boolean) => call<ReturnCase>(`/cases/${id}/check`, { use_memory: useMemory }),
  approve: (id: string, approved: boolean) => call<ReturnCase>(`/cases/${id}/approve`, { approved }),
  addNote: (note: { text: string; author: string; at: string }) =>
    call<{ note: Note; finding: Finding; reopened: string[] }>("/notes", note),
  beliefs: (place: string) => call<Memory[]>(`/beliefs/${encodeURIComponent(place)}`),
  trace: (since: number) => call<{ next: number; steps: Step[] }>(`/trace?since=${since}`),
  reset: () => call<AppState>("/reset", {}),
};

export const api: typeof server = recorded ? replay : server;
