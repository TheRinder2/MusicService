import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  // При сборке в Docker все пути относительные
  base: '/',
})
