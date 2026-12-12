import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Dev server on 5190 (pdf-rag-qa-accessibility-portal uses 5173, faiss-why-not-search-explainer 5180).
// /api/* is forwarded to the FastAPI backend on 8020.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5190,
    strictPort: true,
    proxy: { '/api': 'http://localhost:8020' },
  },
})
