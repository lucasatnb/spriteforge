// Gera standalone/dist/editor.{js,css} e depois INICIAR.html (via assemble.mjs).
// Uso: pnpm build:standalone
import { build } from 'esbuild'
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs'
import postcss from 'postcss'
import tailwind from '@tailwindcss/postcss'
import { execFileSync } from 'node:child_process'

const dist = new URL('./dist/', import.meta.url)
mkdirSync(dist, { recursive: true })

await build({
  entryPoints: [new URL('./main.tsx', import.meta.url).pathname],
  bundle: true,
  minify: true,
  format: 'iife',
  jsx: 'automatic',
  loader: { '.png': 'dataurl' },
  define: { 'process.env.NODE_ENV': '"production"' },
  outfile: new URL('./editor.js', dist).pathname,
})

const cssPath = new URL('../app/globals.css', import.meta.url).pathname
const css = await postcss([tailwind()]).process(readFileSync(cssPath, 'utf8'), { from: cssPath })
writeFileSync(new URL('./editor.css', dist), css.css)

execFileSync(process.execPath, [new URL('./assemble.mjs', import.meta.url).pathname], { stdio: 'inherit' })
