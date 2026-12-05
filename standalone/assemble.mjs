import { readFileSync, writeFileSync } from 'node:fs'

const js = readFileSync(new URL('./dist/editor.js', import.meta.url), 'utf8').replace(
  /<\/script/gi,
  '<\\/script',
)
const css = readFileSync(new URL('./dist/editor.css', import.meta.url), 'utf8')

const html = `<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>SpriteForge — Montagem e Animação 2D</title>
<style>${css}</style>
<style>
html, body { margin: 0; background: #0a0a0a; font-family: ui-sans-serif, system-ui, -apple-system, sans-serif; }
#root { height: 100dvh; }
</style>
</head>
<body>
<div id="root"></div>
<script>${js}</script>
</body>
</html>
`

writeFileSync(new URL('../INICIAR.html', import.meta.url), html)
console.log('INICIAR.html gerado com sucesso')
