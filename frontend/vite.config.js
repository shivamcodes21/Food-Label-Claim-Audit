import fs from 'node:fs'
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// The browser only allows camera access on https:// or on localhost.
// To test the barcode scanner on your PHONE, create certs/key.pem and certs/cert.pem
// (see README, "Use your phone as the scanner") — Vite then serves https automatically.
const hasCerts = fs.existsSync('certs/key.pem') && fs.existsSync('certs/cert.pem')

export default defineConfig({
  plugins: [react()],
  server: {
    host: true,            // also reachable from your phone on the same Wi-Fi
    port: 5173,
    https: hasCerts ? { key: fs.readFileSync('certs/key.pem'), cert: fs.readFileSync('certs/cert.pem') } : undefined,
    // Every request to /api or /uploads is forwarded to the FastAPI backend.
    // So the app works from any device without hard-coding "localhost:8000".
    proxy: {
      '/api': 'http://localhost:8000',
      '/uploads': 'http://localhost:8000',
    },
  },
})
