import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// Khi phát triển (npm run dev), chuyển /api sang server Python ở cổng 8000.
export default defineConfig({
  plugins: [react()],
  server: { proxy: { '/api': 'http://127.0.0.1:8000' } },
  build: { chunkSizeWarningLimit: 1500 },
})
