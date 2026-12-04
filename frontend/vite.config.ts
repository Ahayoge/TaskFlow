import { defineConfig } from "vite";

const proxy = { "/api": "http://127.0.0.1:8000" };

export default defineConfig({
  server: { host: "127.0.0.1", proxy, strictPort: true },
  preview: { host: "127.0.0.1", proxy },
});
