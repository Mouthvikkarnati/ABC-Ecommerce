import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  // Same-origin API calls in dev so the SameSite refresh cookie is sent.
  server: {
    proxy: {
      '/api': 'http://127.0.0.1:8000',
    },
  },
})
