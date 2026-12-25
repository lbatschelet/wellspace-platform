import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

/** Builds the gallery only. The apps take the components straight from src/. */
export default defineConfig({ base: './', plugins: [react()] })
