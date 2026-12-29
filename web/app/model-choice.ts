import { api } from "./audit-api";
export type Profile = {
  provider: string;
  model: string;
  capability: "chat" | "embedding";
  context: number;
  output: number;
  temperature: number | null;
  timeout: number;
  retries: number;
  cache: boolean;
  device: "auto" | "cpu";
  model_mib: number;
  input_price: number | null;
  output_price: number | null;
};
export type Choice = {
  handle: string;
  profile: Profile;
  endpoint: string;
  categories: string;
};
export async function selection(task: string, localOnly = false) {
  const c = await api<Choice & { active: boolean }>("/models/choice/" + task);
  if (!c.active)
    throw Error(
      "No active model for this task. Review routing and local-only mode in AI Settings.",
    );
  if (localOnly && c.profile.provider !== "ollama")
    throw Error("This strategy requires a local profile.");
  return c;
}
