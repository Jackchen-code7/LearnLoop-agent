import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

// 开发期把 /api 代理到 Flask，避免跨域与环境变量。
// 生产构建由 Flask 或反向代理托管，前端只用相对路径 /api。
export default defineConfig({
  plugins: [vue()],
  server: {
    // 显式绑 127.0.0.1：Vite 7 默认监听 localhost，在 Windows 上会解析到 ::1，
    // 结果用 127.0.0.1 访问时连不上（curl / 脚本 / 截图工具都会踩）。
    host: '127.0.0.1',
    port: 5173,
    strictPort: true,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
        // SSE 必须关闭代理缓冲，否则事件会被攒着一起吐
        configure: (proxy) => {
          proxy.on('proxyRes', (proxyRes) => {
            if (String(proxyRes.headers['content-type']).includes('text/event-stream')) {
              proxyRes.headers['cache-control'] = 'no-cache'
            }
          })
        },
      },
    },
  },
  build: {
    outDir: 'dist',
    sourcemap: false,
  },
})
