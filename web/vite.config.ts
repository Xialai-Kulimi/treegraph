import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  base: '/',
  plugins: [react()],
  server: { proxy: { '/api': 'http://127.0.0.1:8650' } },
  preview: { proxy: { '/api': 'http://127.0.0.1:8650' } },
  build: { outDir: process.env.VITE_STATIC === '1' ? 'dist-static' : 'dist', chunkSizeWarningLimit: 2000 },
})
