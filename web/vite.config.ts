import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
    host: true,
    proxy: { '/api': process.env.VITE_API_TARGET ?? 'http://localhost:8000' },
  },
  build: {
    rolldownOptions: {
      output: {
        codeSplitting: {
          groups: [
            // Charts load only with the pages that draw them.
            { name: 'recharts', test: /node_modules[\\/](recharts|d3-|victory-vendor|internmap|decimal\.js-light|es-toolkit|eventemitter3|immer|reselect|redux|@reduxjs|react-redux|tiny-invariant)/, priority: 2, includeDependenciesRecursively: false },
            // Icons: the shell's few load up front; the rest share one lazy file instead of one tiny file per icon.
            { name: 'icons-shell', test: /node_modules[\\/]lucide-react/, tags: ['$initial'], priority: 2 },
            { name: 'icons', test: /node_modules[\\/]lucide-react/, priority: 1 },
          ],
        },
      },
    },
  },
})
