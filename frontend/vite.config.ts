import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react()],
  worker: { format: 'es' }, // MapLibre 6 starts its worker as a module worker
  server: {
    // In development the API runs on Django's port; in production VITE_API_URL points at it.
    proxy: { '/api': 'http://127.0.0.1:8000' },
  },
})
