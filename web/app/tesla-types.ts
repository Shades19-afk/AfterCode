import type { Scenario, Run } from "./scout-types";
export const profiles = [
  "normal",
  "impatient",
  "mobile",
  "poor network",
  "keyboard",
  "non-technical",
];
export const settings = {
  url: "",
  profiles: ["normal"],
  max_pages: 3,
  max_interactions: 60,
  budget_s: 90,
  attempts: 3,
  timeout_ms: 2500,
};
export type Control = {
  mobile_only: boolean;
  id: string;
  name: string;
  reason: string;
  role: string;
  type: string;
  href: string;
  required: boolean;
  pattern: boolean;
  min: string;
  max: string;
  minlength: number;
  maxlength: number;
  options: string[];
};
export type View = {
  warnings: string[];
  url: string;
  forms: number;
  truncated: boolean;
  controls: Control[];
  signals: { kind: string; visible: boolean; populated: boolean }[];
};
export type Proposal = {
  id: string;
  kind: string;
  profile: string;
  purpose: string;
  expected: string;
  review: boolean;
  synthetic: string;
  confidence: string;
  scenario: Scenario;
  heuristic: boolean;
  elements: string[];
  permissions: string[];
  cleanup: string;
  preconditions: string;
  rationale: string;
  repeatable: boolean;
};
export type Choice = {
  id: string;
  expected: string;
  persist: boolean;
  repeat: boolean;
};
export type Attempt = {
  run: string;
  step: string;
  classification: string;
  duration: number;
  status: string;
  message: string;
  signals: string[];
  screenshot: string;
  observed: { action: string; url: string; status: string }[];
};
export type Result = Attempt & {
  expected: string;
  source: string;
  consistency: string;
  attempts: Attempt[];
};
export type Plan = {
  id: string;
  phase: string;
  busy: boolean;
  paused: boolean;
  notice: string;
  settings: typeof settings;
  live: Run | null;
  pages: View[];
  cases: Proposal[];
  elapsed: number;
  results: Record<string, Result>;
  baselines: { url: string; status: string; run: string; issues: string[] }[];
  coverage: {
    discovered: number;
    eligible: number;
    tested: number;
    untested: string[];
    verified: number;
    confirmed: number;
    review: number;
    skipped: number;
    spent: number;
  };
};
export async function api<T>(route: string, data?: object): Promise<T> {
  const response = await fetch(
    "/api/tesla/" + route,
    data
      ? {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-Aftercode": "local",
          },
          body: JSON.stringify(data),
        }
      : { cache: "no-store" },
  );
  const payload = await response.json();
  if (!response.ok) throw Error(payload.detail || "TESLA unavailable");
  return payload;
}
export function saveText(name: string, text: string) {
  const url = URL.createObjectURL(new Blob([text], { type: "text/plain" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 10000);
}
