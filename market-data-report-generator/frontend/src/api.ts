// Thin API client for the Flask backend.

export type CatalogItem = { id: string; label: string; source: string };
export type CatalogGroup = {
  group: string;
  icon: string;
  blurb: string;
  items: CatalogItem[];
};

export type ItemStatus = "pending" | "capturing" | "done" | "failed" | "skipped";

export type TaskStatus = {
  id: string;
  state: "running" | "done" | "error";
  percent: number;
  message: string;
  items: Record<string, ItemStatus>;
  has_docx: boolean;
  has_pdf: boolean;
  error: string | null;
};

export async function fetchCatalog(): Promise<CatalogGroup[]> {
  const r = await fetch("/api/catalog");
  if (!r.ok) throw new Error("Failed to load catalog");
  return r.json();
}

export async function startGenerate(
  selected: string[],
  formats: string[],
  marketStatus: string
): Promise<string> {
  const r = await fetch("/api/generate", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ selected, formats, market_status: marketStatus }),
  });
  const data = await r.json();
  if (!r.ok) throw new Error(data.error || "Failed to start");
  return data.task_id as string;
}

export async function fetchStatus(taskId: string): Promise<TaskStatus> {
  const r = await fetch(`/api/status/${taskId}`);
  if (!r.ok) throw new Error(`status ${r.status}`); // includes 404 for unknown/expired tasks
  return r.json();
}

export async function cancelGenerate(taskId: string): Promise<void> {
  // Graceful cancel: backend stops capturing and finalizes with what's captured so far.
  await fetch(`/api/cancel/${taskId}`, { method: "POST" });
}

export function downloadUrl(taskId: string, fmt: "docx" | "pdf"): string {
  return `/api/download/${taskId}/${fmt}`;
}
