import { defineConfig, loadEnv } from 'vite';
import react from '@vitejs/plugin-react';

// Dev proxy keeps the browser same-origin with the FastAPI backend,
// so local development needs no CORS change. In production set
// VITE_API_BASE_URL to the backend origin (for example the Render URL)
// and add the deployed frontend origin to CITIZEN_FRONTEND_ORIGINS
// on the backend. No secrets belong in this file or in VITE_* vars.
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '');
  const backend = env.VITE_DEV_BACKEND_URL || 'http://127.0.0.1:8000';
  return {
    plugins: [react()],
    server: {
      port: 5173,
      proxy: {
        '/v1': { target: backend, changeOrigin: true },
        '/health': { target: backend, changeOrigin: true },
      },
    },
    preview: { port: 4173 },
  };
});
