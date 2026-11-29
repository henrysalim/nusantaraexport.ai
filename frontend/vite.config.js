import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  // Baca file .env dari root repo (satu sumber env untuk frontend & backend).
  // Hanya variabel berawalan VITE_ yang diekspos ke bundle browser; secret backend tidak ikut.
  envDir: '..',
})
