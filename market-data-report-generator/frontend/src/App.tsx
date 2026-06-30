import { useEffect, useMemo, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import {
  fetchCatalog,
  startGenerate,
  fetchStatus,
  cancelGenerate,
  type CatalogGroup,
  type TaskStatus,
} from "./api";
import { SelectionStage } from "./components/SelectionStage";
import { ProgressStage } from "./components/ProgressStage";
import { ResultStage } from "./components/ResultStage";
import { BrandMark } from "./components/BrandMark";

type Stage = "select" | "progress" | "result";

const TASK_KEY = "mdrg_active_task"; // survives page refresh so progress isn't lost

export default function App() {
  const [catalog, setCatalog] = useState<CatalogGroup[]>([]);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [formats, setFormats] = useState<Set<string>>(new Set(["docx", "pdf"]));
  const [marketStatus, setMarketStatus] = useState("Closed");
  // Restore an in-flight task from a previous page load (refresh-safe).
  const [stage, setStage] = useState<Stage>(() =>
    localStorage.getItem(TASK_KEY) ? "progress" : "select"
  );
  const [taskId, setTaskId] = useState<string | null>(
    () => localStorage.getItem(TASK_KEY)
  );
  const [status, setStatus] = useState<TaskStatus | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false); // single-flight guard

  // Load catalog and default-select everything
  useEffect(() => {
    fetchCatalog()
      .then((c) => {
        setCatalog(c);
        setSelected(new Set(c.flatMap((g) => g.items.map((i) => i.id))));
      })
      .catch((e) => setError(String(e)));
  }, []);

  const allIds = useMemo(
    () => catalog.flatMap((g) => g.items.map((i) => i.id)),
    [catalog]
  );

  // Poll status while a task is active (progress OR a just-restored task).
  useEffect(() => {
    if (!taskId || stage === "select") return;
    let alive = true;
    const tick = async () => {
      try {
        const s = await fetchStatus(taskId);
        if (!alive) return;
        setStatus(s);
        if (s.state === "done") {
          localStorage.removeItem(TASK_KEY);
          setStage("result");
        } else if (s.state === "error") {
          localStorage.removeItem(TASK_KEY);
          setError(s.error || "Generation failed");
        }
      } catch (e: any) {
        // 404 → the task no longer exists on the server (e.g. server restarted): reset.
        if (String(e?.message || e).includes("404")) {
          localStorage.removeItem(TASK_KEY);
          if (alive) reset();
        }
      }
    };
    tick();
    const iv = setInterval(tick, 1200);
    return () => {
      alive = false;
      clearInterval(iv);
    };
  }, [taskId, stage]);

  const onGenerate = async () => {
    if (submitting || stage !== "select") return; // prevent double-submit
    setSubmitting(true);
    setError(null);
    try {
      const id = await startGenerate([...selected], [...formats], marketStatus);
      localStorage.setItem(TASK_KEY, id);
      setTaskId(id);
      setStatus(null);
      setStage("progress");
    } catch (e) {
      setError(String(e));
    } finally {
      setSubmitting(false);
    }
  };

  // Graceful cancel: tell the backend to stop capturing and finalize with what's captured.
  // Keep polling — the backend will move the task to "done" with the partial report.
  const [cancelling, setCancelling] = useState(false);
  const onCancel = async () => {
    if (!taskId || cancelling) return;
    setCancelling(true);
    try {
      await cancelGenerate(taskId);
    } catch {
      /* ignore — still polling */
    }
  };

  const reset = () => {
    localStorage.removeItem(TASK_KEY);
    setStage("select");
    setTaskId(null);
    setStatus(null);
    setError(null);
    setCancelling(false);
  };

  return (
    <div className="relative min-h-screen">
      <div className="aurora" />
      <div className="grid-overlay" />

      {/* Top brand bar */}
      <header className="relative z-10 mx-auto flex max-w-6xl items-center justify-between px-6 pt-7">
        <BrandMark />
        <motion.span
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ delay: 0.4 }}
          className="hidden text-xs font-medium tracking-wide text-white/40 sm:block"
        >
          Day-End Market Reports
        </motion.span>
      </header>

      <main className="relative z-10 mx-auto max-w-6xl px-6 pb-24">
        <AnimatePresence mode="wait">
          {stage === "select" && (
            <SelectionStage
              key="select"
              catalog={catalog}
              selected={selected}
              setSelected={setSelected}
              allIds={allIds}
              formats={formats}
              setFormats={setFormats}
              marketStatus={marketStatus}
              setMarketStatus={setMarketStatus}
              onGenerate={onGenerate}
              submitting={submitting}
              error={error}
            />
          )}
          {stage === "progress" && (
            <ProgressStage
              key="progress"
              catalog={catalog}
              // On refresh the server status is the source of truth for which items are running.
              selected={status ? Object.keys(status.items) : [...selected]}
              status={status}
              error={error}
              cancelling={cancelling}
              onCancel={onCancel}
              onBack={reset}
            />
          )}
          {stage === "result" && status && taskId && (
            <ResultStage
              key="result"
              taskId={taskId}
              status={status}
              catalog={catalog}
              onRestart={reset}
            />
          )}
        </AnimatePresence>
      </main>
    </div>
  );
}
