import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// The dev server runs on 5180 (so it doesn't clash with pdf-rag-qa-accessibility-portal on 5173)
// and forwards /api/* to the FastAPI backend on 8010.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5180,
    strictPort: true,
    proxy: { '/api': 'http://localhost:8010' },
  },
})
