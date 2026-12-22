import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'
import { sitePlugin } from './build/site.ts'

export default defineConfig({
  plugins: [react(), sitePlugin()],
  server: {
    port: Number(process.env.WEB_PORT || 5173),
    strictPort: true,
    proxy: {
      '/api': `http://localhost:${process.env.API_PORT || 8000}`,
    },
  },
  build: {
    rolldownOptions: {
      output: {
        codeSplitting: {
          groups: [
            {
              name: 'charts',
              test: /[\\/]src[\\/]charts[\\/]/,
              priority: 30,
              includeDependenciesRecursively: false,
            },
          ],
        },
      },
    },
  },
  test: {
    environment: 'jsdom',
    setupFiles: 'src/test/setup.ts',
    css: false,
    env: { VITE_THINKING: 'off' },
  },
})
