import { defineConfig } from "vite";
const server = {
  port: 5173,
  strictPort: true,
  proxy: { "/api": "http://127.0.0.1:8123" },
};
export default defineConfig({ server, preview: server });
