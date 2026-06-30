import { motion } from "framer-motion";
import { Download, FileText, FileType2, RotateCcw, CheckCircle2, AlertTriangle } from "lucide-react";
import { downloadUrl, type CatalogGroup, type TaskStatus } from "../api";

type Props = {
  taskId: string;
  status: TaskStatus;
  catalog: CatalogGroup[];
  onRestart: () => void;
};

export function ResultStage({ taskId, status, catalog, onRestart }: Props) {
  const items = status.items;
  const total = Object.keys(items).length;
  const done = Object.values(items).filter((s) => s === "done").length;
  const failed = Object.entries(items).filter(([, s]) => s === "failed");

  const labels: Record<string, string> = {};
  catalog.forEach((g) => g.items.forEach((i) => (labels[i.id] = i.label)));

  return (
    <motion.div
      initial={{ opacity: 0, scale: 0.96 }}
      animate={{ opacity: 1, scale: 1 }}
      exit={{ opacity: 0 }}
      transition={{ duration: 0.45, ease: "easeOut" }}
      className="pt-16"
    >
      <div className="mx-auto max-w-2xl text-center">
        <motion.div
          initial={{ scale: 0, rotate: -20 }}
          animate={{ scale: 1, rotate: 0 }}
          transition={{ type: "spring", stiffness: 200, damping: 14, delay: 0.1 }}
          className="mx-auto mb-6 grid h-20 w-20 place-items-center rounded-3xl bg-gradient-to-br from-emerald-400 to-emerald-600 shadow-xl shadow-emerald-500/30"
        >
          <CheckCircle2 className="h-11 w-11 text-white" />
        </motion.div>

        <h2 className="text-3xl font-extrabold tracking-tight text-white">
          Your report is ready
        </h2>
        <p className="mt-2 text-white/50">
          Captured <span className="font-semibold text-white">{done}</span> of{" "}
          {total} data points and assembled your market data report.
        </p>

        {/* Download cards */}
        <div className="mt-9 flex flex-col justify-center gap-3 sm:flex-row">
          {status.has_docx && (
            <DownloadCard
              href={downloadUrl(taskId, "docx")}
              icon={<FileText className="h-6 w-6" />}
              title="Word Document"
              sub=".docx · editable"
            />
          )}
          {status.has_pdf && (
            <DownloadCard
              href={downloadUrl(taskId, "pdf")}
              icon={<FileType2 className="h-6 w-6" />}
              title="PDF Document"
              sub=".pdf · print-ready"
            />
          )}
        </div>

        {/* Download both at once */}
        {status.has_docx && status.has_pdf && (
          <button
            onClick={() => downloadBoth(taskId)}
            className="mt-4 inline-flex items-center gap-2 rounded-xl bg-brand-red/15 px-5 py-2.5 text-sm font-semibold text-brand-red ring-1 ring-brand-red/40 transition hover:bg-brand-red/25"
          >
            <Download className="h-4 w-4" />
            Download both (Word + PDF)
          </button>
        )}

        {failed.length > 0 && (
          <div className="mx-auto mt-8 max-w-md rounded-2xl border border-amber-500/20 bg-amber-500/[0.06] p-4 text-left">
            <div className="mb-2 flex items-center gap-2 text-sm font-semibold text-amber-300">
              <AlertTriangle className="h-4 w-4" />
              {failed.length} item{failed.length > 1 ? "s" : ""} couldn’t be captured
            </div>
            <ul className="space-y-1 text-xs text-amber-200/70">
              {failed.map(([id]) => (
                <li key={id}>· {labels[id] ?? id}</li>
              ))}
            </ul>
            <p className="mt-2 text-[11px] text-white/40">
              These appear as placeholders in the report. Try regenerating — sources
              occasionally rate-limit automated access.
            </p>
          </div>
        )}

        <button
          onClick={onRestart}
          className="mt-9 inline-flex items-center gap-2 rounded-xl border border-white/15 bg-white/5 px-6 py-2.5 text-sm font-medium text-white/80 transition hover:bg-white/10"
        >
          <RotateCcw className="h-4 w-4" />
          Generate another
        </button>
      </div>
    </motion.div>
  );
}

// Trigger both downloads from one click (staggered so the browser doesn't drop the 2nd).
function downloadBoth(taskId: string) {
  const fire = (fmt: "docx" | "pdf") => {
    const a = document.createElement("a");
    a.href = downloadUrl(taskId, fmt);
    a.download = "";
    document.body.appendChild(a);
    a.click();
    a.remove();
  };
  fire("docx");
  setTimeout(() => fire("pdf"), 800);
}

function DownloadCard({
  href,
  icon,
  title,
  sub,
}: {
  href: string;
  icon: JSX.Element;
  title: string;
  sub: string;
}) {
  return (
    <motion.a
      href={href}
      whileHover={{ y: -3, scale: 1.02 }}
      whileTap={{ scale: 0.98 }}
      className="group relative flex min-w-[220px] items-center gap-4 overflow-hidden rounded-2xl border border-white/10 bg-white/[0.04] p-4 text-left backdrop-blur transition hover:border-brand-red/40"
    >
      <span className="grid h-12 w-12 place-items-center rounded-xl bg-gradient-to-br from-brand-red to-brand-redDark text-white shadow-lg shadow-brand-red/30">
        {icon}
      </span>
      <span className="flex-1">
        <span className="block text-sm font-bold text-white">{title}</span>
        <span className="block text-xs text-white/40">{sub}</span>
      </span>
      <Download className="h-5 w-5 text-white/40 transition group-hover:text-brand-red" />
    </motion.a>
  );
}
