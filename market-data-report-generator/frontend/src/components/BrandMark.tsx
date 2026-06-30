import { motion } from "framer-motion";

export function BrandMark() {
  return (
    <motion.div
      initial={{ opacity: 0, x: -16 }}
      animate={{ opacity: 1, x: 0 }}
      transition={{ duration: 0.5 }}
      className="flex items-center gap-3"
    >
      {/* Two red bookend bars — brand mark motif */}
      <div className="flex items-center gap-[3px]">
        <span className="block h-7 w-[5px] rounded-full bg-gradient-to-b from-brand-red to-brand-redDark" />
        <span className="block h-7 w-[5px] rounded-full bg-gradient-to-b from-brand-red to-brand-redDark" />
      </div>
      <div className="leading-tight">
        <div className="text-[15px] font-extrabold tracking-tight text-white">
          MARKETLENS
        </div>
        <div className="text-[10px] font-medium uppercase tracking-[0.25em] text-white/40">
          Market Intelligence
        </div>
      </div>
    </motion.div>
  );
}
