import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const __dirname = path.dirname(fileURLToPath(import.meta.url))

// Sau khi build: copy index.html đã build sang www/kt.html để Frappe render qua jinja
function copyIndexToWww() {
  return {
    name: 'copy-index-to-www-kt',
    writeBundle() {
      const src = path.resolve(__dirname, '../vn_accounting/public/frontend/index.html')
      const dest = path.resolve(__dirname, '../vn_accounting/www/kt.html')
      fs.mkdirSync(path.dirname(dest), { recursive: true })
      fs.copyFileSync(src, dest)
    }
  }
}

const proxyOptions = { target: 'http://127.0.0.1:8000', ws: true, changeOrigin: false }

export default defineConfig({
  plugins: [vue(), copyIndexToWww()],
  base: '/assets/vn_accounting/frontend/',
  build: {
    outDir: '../vn_accounting/public/frontend',
    emptyOutDir: true
  },
  server: {
    port: 8080,
    proxy: {
      '^/app': proxyOptions,
      '^/api': proxyOptions,
      '^/assets': proxyOptions,
      '^/files': proxyOptions,
      '^/login': proxyOptions,
      '^/private': proxyOptions
    }
  }
})
