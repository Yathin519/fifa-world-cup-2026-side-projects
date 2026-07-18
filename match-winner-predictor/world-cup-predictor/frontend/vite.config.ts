import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [
    react(),
    {
      name: 'spa-fallback',
      configureServer(server) {
        server.middlewares.use((req, _res, next) => {
          // Serve index.html for app routes only. Must NOT intercept Vite's
          // internal dev modules (/@vite/client, /@react-refresh, /@id/…),
          // source files (/src/…), node_modules, or the API proxy — otherwise
          // the dev runtime 404s and React never mounts.
          if (
            req.url &&
            !req.url.startsWith('/api') &&
            !req.url.startsWith('/@') &&
            !req.url.startsWith('/src') &&
            !req.url.startsWith('/node_modules') &&
            !req.url.includes('.')
          ) {
            req.url = '/index.html'
          }
          next()
        })
      },
    },
  ],
  appType: 'spa',
  server: {
    port: 3000,
    proxy: {
      '/api': {
        target: 'http://localhost:3001',
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, '')
      }
    }
  }
})
