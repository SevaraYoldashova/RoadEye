import { defineConfig } from 'vitest/config'
import react from '@vitejs/plugin-react'

const target = process.env.VITE_API_PROXY || 'http://localhost:8080'

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': { target, changeOrigin: true, timeout: 120000 },
      '/uploads': { target, changeOrigin: true },
    },
  },
  preview: {
    port: 5173,
    proxy: {
      '/api': { target, changeOrigin: true, timeout: 120000 },
      '/uploads': { target, changeOrigin: true },
    },
  },
  build: { chunkSizeWarningLimit: 900 },
  test: { environment: 'node', include: ['src/**/*.test.ts'] },
})
