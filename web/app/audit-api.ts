export async function api<T>(path = "", data?: unknown): Promise<T> {
  const res = await fetch(
    "/api/audits" + path,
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
  if (!res.ok)
    throw Error((await res.json()).detail || "Audit service unavailable");
  return res.json();
}
