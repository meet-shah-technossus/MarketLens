import { motion } from "framer-motion";
import {
  CandlestickChart,
  BarChart3,
  Globe2,
  Check,
  FileText,
  FileType2,
  Sparkles,
  ArrowRight,
  CircleDot,
} from "lucide-react";
import type { CatalogGroup } from "../api";

const GROUP_ICON: Record<string, JSX.Element> = {
  candlestick: <CandlestickChart className="h-5 w-5" />,
  chart: <BarChart3 className="h-5 w-5" />,
  globe: <Globe2 className="h-5 w-5" />,
};

type Props = {
  catalog: CatalogGroup[];
  selected: Set<string>;
  setSelected: (s: Set<string>) => void;
  allIds: string[];
  formats: Set<string>;
  setFormats: (s: Set<string>) => void;
  marketStatus: string;
  setMarketStatus: (s: string) => void;
  onGenerate: () => void;
  submitting: boolean;
  error: string | null;
};

export function SelectionStage({
  catalog,
  selected,
  setSelected,
  allIds,
  formats,
  setFormats,
  marketStatus,
  setMarketStatus,
  onGenerate,
  submitting,
  error,
}: Props) {
  const toggle = (id: string) => {
    const next = new Set(selected);
    next.has(id) ? next.delete(id) : next.add(id);
    setSelected(next);
  };
  const toggleGroup = (ids: string[]) => {
    const allOn = ids.every((i) => selected.has(i));
    const next = new Set(selected);
    ids.forEach((i) => (allOn ? next.delete(i) : next.add(i)));
    setSelected(next);
  };
  const toggleFormat = (f: string) => {
    const next = new Set(formats);
    next.has(f) ? next.delete(f) : next.add(f);
    if (next.size === 0) next.add(f); // keep at least one
    setFormats(next);
  };

  const count = selected.size;

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0, y: -20 }}
      transition={{ duration: 0.4 }}
    >
      {/* Hero */}
      <section className="pt-12 text-center sm:pt-16">
        <motion.div
          initial={{ opacity: 0, y: 14 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.1 }}
          className="mx-auto mb-5 inline-flex items-center gap-2 rounded-full border border-white/10 bg-white/5 px-4 py-1.5 text-xs font-medium text-white/60 backdrop-blur"
        >
          <Sparkles className="h-3.5 w-3.5 text-brand-red" />
          Real-time market capture · one click
        </motion.div>

        <motion.h1
          initial={{ opacity: 0, y: 18 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.18 }}
          className="text-balance text-4xl font-extrabold leading-[1.05] tracking-tight sm:text-6xl"
        >
          <span className="text-gradient">Market Data Report</span>
          <br />
          <span className="text-white/90">Generator</span>
        </motion.h1>

        <motion.p
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ delay: 0.3 }}
          className="mx-auto mt-5 max-w-xl text-pretty text-[15px] leading-relaxed text-white/50"
        >
          Pick the data you need. We capture live screenshots from the markets,
          crop them clean, and assemble a polished, branded report — Word &amp; PDF,
          ready to share.
        </motion.p>
      </section>

      {/* Toolbar: count + select all/clear */}
      <motion.div
        initial={{ opacity: 0, y: 14 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.36 }}
        className="mt-12 flex flex-wrap items-center justify-between gap-3"
      >
        <div className="flex items-center gap-2 text-sm text-white/60">
          <CircleDot className="h-4 w-4 text-brand-red" />
          <span>
            <span className="font-semibold text-white">{count}</span> of{" "}
            {allIds.length} selected
          </span>
        </div>
        <div className="flex gap-2">
          <button
            onClick={() => setSelected(new Set(allIds))}
            className="rounded-full border border-white/10 bg-white/5 px-4 py-1.5 text-xs font-medium text-white/70 transition hover:border-white/25 hover:text-white"
          >
            Select all
          </button>
          <button
            onClick={() => setSelected(new Set())}
            className="rounded-full border border-white/10 bg-white/5 px-4 py-1.5 text-xs font-medium text-white/70 transition hover:border-white/25 hover:text-white"
          >
            Clear
          </button>
        </div>
      </motion.div>

      {/* Category groups */}
      <div className="mt-6 space-y-7">
        {catalog.map((group, gi) => {
          const ids = group.items.map((i) => i.id);
          const allOn = ids.every((i) => selected.has(i));
          const someOn = ids.some((i) => selected.has(i));
          return (
            <motion.section
              key={group.group}
              initial={{ opacity: 0, y: 24 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.4 + gi * 0.08 }}
              className="glass rounded-3xl p-5 sm:p-6"
            >
              <div className="mb-4 flex items-center justify-between">
                <div className="flex items-center gap-3">
                  <div className="grid h-10 w-10 place-items-center rounded-xl bg-gradient-to-br from-brand-red/30 to-brand-red/5 text-brand-red ring-1 ring-brand-red/20">
                    {GROUP_ICON[group.icon] ?? <BarChart3 className="h-5 w-5" />}
                  </div>
                  <div>
                    <h2 className="text-base font-bold text-white">
                      {group.group}
                    </h2>
                    <p className="text-xs text-white/40">{group.blurb}</p>
                  </div>
                </div>
                <button
                  onClick={() => toggleGroup(ids)}
                  className={`rounded-full px-3 py-1 text-[11px] font-semibold transition ${
                    allOn
                      ? "bg-brand-red/15 text-brand-red ring-1 ring-brand-red/30"
                      : "bg-white/5 text-white/50 ring-1 ring-white/10 hover:text-white/80"
                  }`}
                >
                  {allOn ? "All on" : someOn ? "Some" : "All off"}
                </button>
              </div>

              <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
                {group.items.map((item) => {
                  const on = selected.has(item.id);
                  return (
                    <motion.button
                      key={item.id}
                      onClick={() => toggle(item.id)}
                      whileHover={{ y: -2 }}
                      whileTap={{ scale: 0.98 }}
                      className={`group relative flex items-center gap-3 overflow-hidden rounded-2xl border p-3.5 text-left transition-colors ${
                        on
                          ? "border-brand-red/40 bg-brand-red/[0.08]"
                          : "border-white/8 bg-white/[0.02] hover:border-white/20"
                      }`}
                    >
                      <span
                        className={`grid h-6 w-6 shrink-0 place-items-center rounded-lg border transition ${
                          on
                            ? "border-brand-red bg-brand-red text-white"
                            : "border-white/20 bg-transparent text-transparent group-hover:border-white/40"
                        }`}
                      >
                        <Check className="h-3.5 w-3.5" strokeWidth={3} />
                      </span>
                      <span className="min-w-0">
                        <span className="block truncate text-sm font-medium text-white/90">
                          {item.label}
                        </span>
                        <span className="block truncate text-[11px] text-white/35">
                          {item.source}
                        </span>
                      </span>
                      {on && (
                        <span className="pointer-events-none absolute -right-6 -top-6 h-16 w-16 rounded-full bg-brand-red/30 blur-2xl" />
                      )}
                    </motion.button>
                  );
                })}
              </div>
            </motion.section>
          );
        })}
      </div>

      {/* Options + Generate */}
      <motion.section
        initial={{ opacity: 0, y: 24 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.7 }}
        className="glass-strong mt-7 rounded-3xl p-5 sm:p-6"
      >
        <div className="flex flex-col gap-6 lg:flex-row lg:items-end lg:justify-between">
          <div className="flex flex-wrap gap-8">
            {/* Format */}
            <div>
              <div className="mb-2 text-xs font-semibold uppercase tracking-wider text-white/40">
                Format
              </div>
              <div className="flex gap-2">
                <FormatChip
                  active={formats.has("docx")}
                  onClick={() => toggleFormat("docx")}
                  icon={<FileText className="h-4 w-4" />}
                  label="Word"
                />
                <FormatChip
                  active={formats.has("pdf")}
                  onClick={() => toggleFormat("pdf")}
                  icon={<FileType2 className="h-4 w-4" />}
                  label="PDF"
                />
              </div>
            </div>
            {/* Market status */}
            <div>
              <div className="mb-2 text-xs font-semibold uppercase tracking-wider text-white/40">
                Market status
              </div>
              <div className="flex gap-2">
                {["Open", "Closed"].map((s) => (
                  <button
                    key={s}
                    onClick={() => setMarketStatus(s)}
                    className={`rounded-xl px-4 py-2 text-sm font-medium transition ${
                      marketStatus === s
                        ? "bg-white/10 text-white ring-1 ring-white/20"
                        : "bg-white/[0.03] text-white/45 ring-1 ring-white/8 hover:text-white/70"
                    }`}
                  >
                    {s}
                  </button>
                ))}
              </div>
            </div>
          </div>

          <motion.button
            onClick={onGenerate}
            disabled={count === 0 || submitting}
            whileHover={{ scale: count === 0 || submitting ? 1 : 1.03 }}
            whileTap={{ scale: count === 0 || submitting ? 1 : 0.97 }}
            className={`group relative inline-flex items-center justify-center gap-2.5 overflow-hidden rounded-2xl px-7 py-4 text-base font-bold shadow-lg transition ${
              count === 0 || submitting
                ? "cursor-not-allowed bg-white/5 text-white/30"
                : "text-white shadow-brand-red/30"
            }`}
          >
            {count > 0 && !submitting && (
              <span className="absolute inset-0 animate-gradient-pan bg-[length:200%_200%] bg-gradient-to-r from-brand-red via-rose-500 to-brand-redDark" />
            )}
            <span className="relative flex items-center gap-2.5">
              {submitting ? "Starting…" : "Generate Report"}
              {!submitting && (
                <ArrowRight className="h-5 w-5 transition group-hover:translate-x-1" />
              )}
            </span>
          </motion.button>
        </div>

        {error && (
          <p className="mt-4 rounded-xl border border-brand-red/30 bg-brand-red/10 px-4 py-2 text-sm text-rose-200">
            {error}
          </p>
        )}
      </motion.section>
    </motion.div>
  );
}

function FormatChip({
  active,
  onClick,
  icon,
  label,
}: {
  active: boolean;
  onClick: () => void;
  icon: JSX.Element;
  label: string;
}) {
  return (
    <button
      onClick={onClick}
      className={`flex items-center gap-2 rounded-xl px-4 py-2 text-sm font-medium transition ${
        active
          ? "bg-brand-red/15 text-brand-red ring-1 ring-brand-red/40"
          : "bg-white/[0.03] text-white/45 ring-1 ring-white/8 hover:text-white/70"
      }`}
    >
      {icon}
      {label}
    </button>
  );
}
