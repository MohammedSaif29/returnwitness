import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// "npm run dev" shows changes live. It sends /api calls to the Python app on port 8000.
// "npm run build:site" makes the copy for GitHub Pages. It replays a recorded run, so it needs no server.
export default defineConfig(({ mode }) => ({
  plugins: [react()],
  base: mode === "recorded" ? "./" : "/",
  build: { outDir: mode === "recorded" ? "site" : "dist" },
  server: { proxy: { "/api": "http://127.0.0.1:8000" } },
}));
