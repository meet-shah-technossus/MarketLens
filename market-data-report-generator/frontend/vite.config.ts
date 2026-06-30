import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Build output goes to ./dist, which Flask serves in production.
// In dev, /api is proxied to the Flask server on :5000.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": "http://127.0.0.1:5000",
    },
  },
  build: {
    outDir: "dist",
    emptyOutDir: true,
  },
});
