export type Step = {
  action: string;
  target?: string;
  by?: string;
  role?: string;
  value?: string;
  timeout_ms?: number | null;
};
export type Scenario = { name: string; url: string; steps: Step[] };
export type Definition = {
  id?: number;
  project_id: number | null;
  scenario: Scenario;
};
export type Project = { id: number; path: string };
export type Config = {
  url: string;
  scenario: Scenario | null;
  project_id: number | null;
  viewport: string;
  browser: string;
  headed: boolean;
  trace: boolean;
  video: boolean;
  timeout_ms: number;
  budget_s: number;
  max_screenshots: number;
};
export type Row = {
  id: string;
  action: string;
  status: string;
  expected: string;
  actual: string;
  locator: string;
  at: string;
  url: string;
  duration_ms: number;
  screenshot: string;
  viewport: string;
};
export type Run = {
  id: string;
  config: Config;
  started_at: string;
  duration_ms: number;
  status: string;
  message: string;
  steps: Row[];
  events: { at: string; step: string; kind: string; message: string }[];
  artifacts: string[];
  frame: number;
};
export type Summary = Pick<
  Run,
  "id" | "duration_ms" | "status" | "started_at"
> & { name: string };
export const base = "/api/scout";
export async function request<T>(path: string, payload?: unknown): Promise<T> {
  const res = await fetch(
    base + path,
    payload
      ? {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-Aftercode": "local",
          },
          body: JSON.stringify(payload),
        }
      : { cache: "no-store" },
  );
  if (!res.ok)
    throw Error((await res.json()).detail || "Browser service unavailable");
  return res.json();
}
export function download(name: string, data: unknown) {
  const md = typeof data === "string";
  const url = URL.createObjectURL(
    new Blob([md ? data : JSON.stringify(data, null, 2)], {
      type: md ? "text/markdown" : "application/json",
    }),
  );
  const a = document.createElement("a");
  a.href = url;
  a.download = name + (md ? ".md" : ".json");
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 10000);
}
export const time = (ms: number) => (ms / 1000).toFixed(1) + "s";
export const project = (p: Project) => p.path.split(/[\\/]/).pop();
export const initial: Config = {
  url: "",
  scenario: null,
  project_id: null,
  viewport: "both",
  browser: "chromium",
  headed: false,
  trace: false,
  video: false,
  timeout_ms: 5000,
  budget_s: 90,
  max_screenshots: 12,
};
