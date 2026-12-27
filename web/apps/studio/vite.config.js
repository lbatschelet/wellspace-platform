import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

const server = 'http://localhost:8000'

export default defineConfig({
  base: '/static/studio/',
  plugins: [react()],
  build: { sourcemap: true },
  server: { port: 5174, proxy: { '/api': server, '/places': server, '/pictures': server } },
})
