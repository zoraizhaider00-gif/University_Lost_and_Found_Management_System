import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Port 3000 matches the default addresses in the backend's .env file
// (CORS_ALLOWED_ORIGINS and FRONTEND_URL), so the two work together without changes.
export default defineConfig({
  plugins: [react()],
  server: { port: 3000, strictPort: true },
  preview: { port: 3000, strictPort: true },
});
