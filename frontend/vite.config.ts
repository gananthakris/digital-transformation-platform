import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// The built app is served by FastAPI from src/opsflow/web.
export default defineConfig({
  plugins: [react(), tailwindcss()],
  build: { outDir: '../src/opsflow/web', emptyOutDir: true },
  server: { proxy: { '/api': 'http://127.0.0.1:8000' } },
})
