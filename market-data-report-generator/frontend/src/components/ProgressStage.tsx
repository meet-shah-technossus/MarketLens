import { motion } from "framer-motion";
import { Loader2, Check, X, Clock, Camera, SkipForward } from "lucide-react";
import type { CatalogGroup, TaskStatus, ItemStatus } from "../api";

type Props = {
  catalog: CatalogGroup[];
  selected: string[];
  status: TaskStatus | null;
  error: string | null;
  cancelling: boolean;
  onCancel: () => void;
  onBack: () => void;
};

const LABELS: Record<string, string> = {};

export function ProgressStage({
  catalog,
  selected,
  status,
  error,
  cancelling,
  onCancel,
  onBack,
}: Props) {
  // Build a label map
  catalog.forEach((g) => g.items.forEach((i) => (LABELS[i.id] = i.label)));

  const pct = status?.percent ?? 0;
  const items = status?.items ?? {};
  const doneCount = Object.values(items).filter((s) => s === "done").length;
  const failCount = Object.values(items).filter((s) => s === "failed").length;

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -20 }}
      transition={{ duration: 0.4 }}
      className="pt-16"
    >
      <div className="mx-auto max-w-3xl">
        {/* Radial + headline */}
        <div className="text-center">
          <div className="relative mx-auto mb-8 grid h-32 w-32 place-items-center">
            <span className="absolute inset-0 rounded-full border-2 border-brand-red/30 animate-pulse-ring" />
            <svg className="h-32 w-32 -rotate-90" viewBox="0 0 120 120">
              <circle
                cx="60"
                cy="60"
                r="52"
                fill="none"
                stroke="rgba(255,255,255,0.08)"
                strokeWidth="8"
              />
              <motion.circle
                cx="60"
                cy="60"
                r="52"
                fill="none"
                stroke="url(#grad)"
                strokeWidth="8"
                strokeLinecap="round"
                strokeDasharray={2 * Math.PI * 52}
                animate={{
                  strokeDashoffset: 2 * Math.PI * 52 * (1 - pct / 100),
                }}
                transition={{ duration: 0.6, ease: "easeOut" }}
              />
              <defs>
                <linearGradient id="grad" x1="0" y1="0" x2="1" y2="1">
                  <stop offset="0%" stopColor="#ED2939" />
                  <stop offset="100%" stopColor="#fb7185" />
                </linearGradient>
              </defs>
            </svg>
            <div className="absolute text-center">
              <div className="text-3xl font-extrabold text-white">
                {Math.round(pct)}
                <span className="text-lg text-white/50">%</span>
              </div>
            </div>
          </div>

          <h2 className="text-2xl font-bold text-white">
            {error ? "Something went wrong" : "Building your report"}
          </h2>
          <p className="mt-2 flex items-center justify-center gap-2 text-sm text-white/50">
            {!error && <Loader2 className="h-4 w-4 animate-spin text-brand-red" />}
            {error ?? status?.message ?? "Starting…"}
          </p>

          <div className="mt-3 text-xs text-white/35">
            {doneCount} done · {failCount} failed · {selected.length} total
          </div>
        </div>

        {/* Per-item live grid */}
        <div className="mt-10 grid grid-cols-1 gap-2 sm:grid-cols-2">
          {selected.map((id, idx) => {
            const st = (items[id] ?? "pending") as ItemStatus;
            return (
              <motion.div
                key={id}
                initial={{ opacity: 0, x: -10 }}
                animate={{ opacity: 1, x: 0 }}
                transition={{ delay: idx * 0.02 }}
                className={`flex items-center gap-3 rounded-xl border px-3.5 py-2.5 ${
                  st === "done"
                    ? "border-emerald-500/25 bg-emerald-500/[0.06]"
                    : st === "failed"
                    ? "border-rose-500/25 bg-rose-500/[0.06]"
                    : st === "capturing"
                    ? "border-brand-red/30 bg-brand-red/[0.07]"
                    : "border-white/8 bg-white/[0.02]"
                }`}
              >
                <StatusDot status={st} />
                <span
                  className={`truncate text-sm ${
                    st === "pending" ? "text-white/40" : "text-white/85"
                  }`}
                >
                  {LABELS[id] ?? id}
                </span>
              </motion.div>
            );
          })}
        </div>

        {/* Cancel / Back controls */}
        <div className="mt-8 text-center">
          {error ? (
            <button
              onClick={onBack}
              className="rounded-xl border border-white/15 bg-white/5 px-6 py-2.5 text-sm font-medium text-white/80 transition hover:bg-white/10"
            >
              Back to selection
            </button>
          ) : (
            <>
              <button
                onClick={onCancel}
                disabled={cancelling}
                className={`inline-flex items-center gap-2 rounded-xl border px-6 py-2.5 text-sm font-medium transition ${
                  cancelling
                    ? "cursor-not-allowed border-white/10 bg-white/5 text-white/40"
                    : "border-brand-red/40 bg-brand-red/10 text-rose-200 hover:bg-brand-red/20"
                }`}
              >
                {cancelling ? "Finalizing…" : "Stop & build report with captured items"}
              </button>
              <p className="mt-2 text-xs text-white/35">
                Skips the remaining captures and builds the report from what's done so far.
              </p>
            </>
          )}
        </div>
      </div>
    </motion.div>
  );
}

function StatusDot({ status }: { status: ItemStatus }) {
  if (status === "done")
    return (
      <span className="grid h-6 w-6 shrink-0 place-items-center rounded-full bg-emerald-500/20 text-emerald-400">
        <Check className="h-3.5 w-3.5" strokeWidth={3} />
      </span>
    );
  if (status === "failed")
    return (
      <span className="grid h-6 w-6 shrink-0 place-items-center rounded-full bg-rose-500/20 text-rose-400">
        <X className="h-3.5 w-3.5" strokeWidth={3} />
      </span>
    );
  if (status === "capturing")
    return (
      <span className="grid h-6 w-6 shrink-0 place-items-center rounded-full bg-brand-red/20 text-brand-red">
        <Camera className="h-3.5 w-3.5 animate-pulse" />
      </span>
    );
  if (status === "skipped")
    return (
      <span className="grid h-6 w-6 shrink-0 place-items-center rounded-full bg-white/5 text-white/30">
        <SkipForward className="h-3.5 w-3.5" />
      </span>
    );
  return (
    <span className="grid h-6 w-6 shrink-0 place-items-center rounded-full bg-white/5 text-white/30">
      <Clock className="h-3.5 w-3.5" />
    </span>
  );
}
