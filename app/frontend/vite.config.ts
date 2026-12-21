import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// Backend port per plan/state.json + architecture.md §10: dev server :8302,
// /api proxied to :8301. /health is root-level (architecture.md §4.1), so it
// gets the same proxy treatment for the masthead status stamp.
// VITE_API_TARGET overrides for non-default setups (tasks.json t02 spec).
const backend = process.env.VITE_API_TARGET ?? "http://127.0.0.1:8301";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 8302,
    proxy: {
      "/api": { target: backend, changeOrigin: true },
      "/health": { target: backend, changeOrigin: true },
    },
  },
  test: {
    environment: "jsdom",
  },
});