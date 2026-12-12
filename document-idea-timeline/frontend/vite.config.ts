import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Dev server on 5200 (pdf-rag-qa-accessibility-portal 5173, faiss-why-not-search-explainer 5180, live-doc-retrieval-tests 5190).
// /api/* is forwarded to the FastAPI backend on 8030.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5200,
    strictPort: true,
    proxy: { '/api': 'http://localhost:8030' },
  },
})
