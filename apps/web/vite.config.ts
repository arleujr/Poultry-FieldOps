import { fileURLToPath, URL } from 'node:url'
import vue from '@vitejs/plugin-vue'
import { VitePWA } from 'vite-plugin-pwa'
import { defineConfig, loadEnv } from 'vite'

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  const appName = env.VITE_APP_NAME || 'Poultry FieldOps'
  const appShortName = env.VITE_APP_SHORT_NAME || 'FieldOps'

  return {
    plugins: [
      {
        name: 'app-name-html',
        transformIndexHtml: (html: string) => html.replaceAll('__APP_NAME__', appName),
      },
      vue(),
      VitePWA({
        registerType: 'autoUpdate',
        includeAssets: ['favicon.svg', 'push-handler.js'],
        manifest: {
          name: appName,
          short_name: appShortName,
          description: 'Operação de campo para avicultura integrada.',
          theme_color: '#123b2a',
          background_color: '#f4f7f4',
          display: 'standalone',
          start_url: '/',
          lang: 'pt-BR',
          icons: [
            { src: '/pwa-192x192.svg', sizes: '192x192', type: 'image/svg+xml', purpose: 'any' },
            { src: '/pwa-512x512.svg', sizes: '512x512', type: 'image/svg+xml', purpose: 'any maskable' },
          ],
        },
        workbox: {
          importScripts: ['push-handler.js'],
          navigateFallback: '/offline.html',
          runtimeCaching: [
            {
              urlPattern: ({ url }) => url.pathname.startsWith('/api/'),
              handler: 'NetworkOnly',
            },
          ],
        },
      }),
    ],
    resolve: { alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) } },
    server: {
      port: 5173,
      proxy: {
        '/api': { target: 'http://localhost:8000', changeOrigin: true },
        '/health': { target: 'http://localhost:8000' },
      },
    },
  }
})
