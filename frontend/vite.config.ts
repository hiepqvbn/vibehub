import tailwind from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { fileURLToPath } from 'node:url'
import { defineConfig, loadEnv } from 'vite'

export default defineConfig(({ mode }) => {
  const envDir = fileURLToPath(new URL('..', import.meta.url))
  const env = loadEnv(mode, envDir, 'VIBEHUB_')
  const port = Number(env.VIBEHUB_FRONTEND_PORT ?? 5175)
  return {
    envDir,
    cacheDir: env.VIBEHUB_VITE_CACHE_DIR ?? (env.VIBEHUB_PROFILE === 'demo' ? 'node_modules/.vite-demo' : 'node_modules/.vite'),
    plugins: [react(), tailwind()],
    build: { license: { fileName: 'DEPENDENCY-LICENSES.md' } },
    server: {
      host: '127.0.0.1',
      port,
      strictPort: true,
      headers: { 'X-Frame-Options': 'DENY', 'Referrer-Policy': 'no-referrer' },
      proxy: {
        '/api/v1': {
          target: `http://127.0.0.1:${env.VIBEHUB_BACKEND_PORT ?? 8800}`,
        },
      },
    },
    preview: { port, strictPort: true },
  }
})
