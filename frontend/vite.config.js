import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

const apiTarget = process.env.VITE_API_TARGET || 'http://127.0.0.1:5000'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    host: '0.0.0.0',
    port: 5173,
    allowedHosts: true,
    proxy: {
      '/api': {
        target: apiTarget,
        changeOrigin: true
      },
      '/uploads': {
        target: apiTarget,
        changeOrigin: true
      },
      '/media': {
        target: apiTarget,
        changeOrigin: true
      },
      '/selfies': {
        target: apiTarget,
        changeOrigin: true
      },
      '/college_ids': {
        target: apiTarget,
        changeOrigin: true
      },
      '/public': {
        target: apiTarget,
        changeOrigin: true
      }
    }
  }
})
