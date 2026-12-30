import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { VitePWA } from 'vite-plugin-pwa'
import { defineConfig } from 'vitest/config'

export default defineConfig({
  // FastAPI serves the finished app at /app/
  base: '/app/',
  plugins: [
    react(),
    tailwindcss(),
    // The service worker saves the app files, so the page opens offline.
    // API answers are not cached here. Attendance lives in IndexedDB.
    VitePWA({
      registerType: 'autoUpdate',
      includeAssets: ['icon.svg'],
      workbox: { globPatterns: ['**/*.{js,css,html,svg,png,woff2}'] },
      manifest: {
        name: 'SyncRoll',
        short_name: 'SyncRoll',
        description: 'Attendance that works without internet',
        theme_color: '#1f4d3f',
        background_color: '#f6f9f8',
        display: 'standalone',
        icons: [
          { src: 'icon-192.png', sizes: '192x192', type: 'image/png' },
          { src: 'icon-512.png', sizes: '512x512', type: 'image/png' },
        ],
      },
    }),
  ],
  server: { proxy: { '/api': 'http://127.0.0.1:8000' } },
  test: { include: ['src/**/*.test.ts'] },
})
