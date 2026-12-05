#!/usr/bin/env bash
# Mac: duplo clique. Linux: ./INICIAR.command
cd "$(dirname "$0")" || exit 1

if ! command -v node >/dev/null 2>&1; then
  echo "Node.js não encontrado. Instale em https://nodejs.org e rode de novo."
  read -r -p "Enter para sair..."; exit 1
fi

PM=npm; pnpm --version >/dev/null 2>&1 && PM=pnpm

if [ ! -d node_modules ]; then
  echo "Instalando dependências na primeira vez ($PM)..."
  $PM install || { read -r -p "Falha ao instalar. Enter para sair..."; exit 1; }
fi

URL="http://localhost:3000"
( sleep 6; (open "$URL" || xdg-open "$URL") >/dev/null 2>&1 ) &
echo "Abrindo o SpriteForge em $URL ..."
$PM run dev
