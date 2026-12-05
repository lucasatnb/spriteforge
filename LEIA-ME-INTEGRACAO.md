# Integração v5 + final

Base: **spriteforge_v5** (editor web com montagem/rig, biblioteca .sprite, CLI em TypeScript, testes).
Trazido da **final** (o que a v5 não tinha):

- `cli/` — CLI/GUI Python (Typer + PySide6), testes, schema, exemplos. `webproject.py`/`webrender.py` foram
  atualizados para entender rig e `.sprite` (verificado contra o `rig.ts`: diferença ~1e-13).
- `demo/` — peças fatiadas, `build_demo.py`, `slice_parts.py`, `personagem.json` e renders (`demo/dist`).
- `standalone/` — `main.tsx` (adaptado às 14 peças da v5), `assemble.mjs`, `build.mjs` (novo) → gera `INICIAR.html`.
- `standalone/INICIAR.antigo.html` — o INICIAR.html da final, **editor antigo**; só como referência.
- `.gitignore` — linhas da final somadas às da v5.

Não trazido de propósito (a v5 já tem versão melhor): editor/toolbar/asset-panel/canvas da final,
`next.config.mjs` com `ignoreBuildErrors` (a v5 usa headers de segurança), layout em inglês.

Para gerar o novo INICIAR.html: `pnpm install` e `pnpm build:standalone`.

## Iniciar o editor
- Windows: duplo clique em `INICIAR.bat`
- Mac/Linux: `INICIAR.command` (instala as dependências na 1ª vez, sobe o servidor e abre http://localhost:3000)
Precisa do Node.js instalado. Feche a janela preta para parar o editor.

## Aba Personagens e as pastas `personagens/` e `fundos/`

O editor agora tem três etapas: **01 Personagens · 02 Montagem · 03 Animação**.

- **Personagens** mostra todos os personagens articulados do projeto (o Cartunesco e os que você criar/importar), com miniatura,
  e a pasta `personagens/`. Ali você: usa o personagem na animação, edita a montagem, **salva na pasta** (grava `personagens/<nome>.sprite`),
  duplica, renomeia, exclui e adiciona à vontade imagens a cada peça (veja "Várias imagens por peça").
- **Animação** ganhou a faixa **Personagens**: todos os personagens do projeto e os `.sprite` da pasta ainda não adicionados
  (clique para adicionar e usar). O seletor **Fundo** lista os vídeos `.mp4` da pasta `fundos/`.
- `personagens/` guarda os `.sprite` (o `cartunesco.sprite` que estava em `public/sprites/` foi movido para lá).
  `fundos/` guarda os fundos em `.mp4` (também `.webm`, `.mov`, `.m4v`). Para adicionar um fundo, copie o arquivo para a pasta.
- O fundo escolhido fica gravado no personagem só pelo **nome** (`videoName`); o vídeo não entra dentro do `.sprite`.
- A pasta só é lida/gravada com o editor aberto pelo `INICIAR.bat` / `INICIAR.command` (servidor local). No `INICIAR.html`
  avulso a aba continua funcionando com importar/baixar `.sprite`, mas sem as pastas. Para o `INICIAR.html` ganhar a aba nova,
  rode `pnpm build:standalone`.
- CLI TypeScript: `pnpm sprite list` (pasta personagens/), `pnpm sprite fundos` (pasta fundos/), `pnpm sprite install` (grava em personagens/).

## Várias imagens por peça (ex.: 10 bocas, um monte de braços)
Uma mesma peça (a boca, o braço…) pode ter até **60 imagens** (a principal + 59 variações), todas no mesmo encaixe/articulação.
- Na aba **Personagens**: cada peça tem **Adicionar imagens** (aceita vários arquivos de uma vez) e as miniaturas de todas as imagens.
- Na aba **Animação**: selecione a peça → "Propriedades do asset" → **Variações**. Em cada frame, clique na miniatura
  (ou aperte 1–9 / 0 para as dez primeiras) para escolher qual imagem aparece.
- Passa pelo spritesheet, `.sprite`, CLI TypeScript e `spriteforge render` (Python). Remover uma imagem devolve os frames que a usavam para a principal.
- Dica: use arquivos do mesmo tamanho para o centro da peça não "pular" entre as imagens.

## Sequências automáticas e o arquivo `.resultado`

A CLI Python produz animações sem abrir o editor. Personagens e fundos podem ser dados pelo **nome** (arquivos das pastas
`personagens/` e `fundos/`) ou por caminho:

```bash
cd cli
python -m spriteforge personagens          # lista os .sprite da pasta
python -m spriteforge fundos               # lista os .mp4 da pasta (largura, altura, duração)
python -m spriteforge moves cartunesco
python -m spriteforge sequence cartunesco \
  --movimentos "Idle:2,Caminhada:4" \
  --fundo praia \
  --saida dist/jornada.mp4
```

Sem `--fundo`, a CLI usa o fundo em vídeo escolhido para o personagem no editor (seletor **Fundo**); `--sem-fundo` desliga.

Cada vídeo gerado (`sequence`, `scene render`, `render`) vem com um **`.resultado`** ao lado (`dist/jornada.resultado`),
um JSON com **tudo o que a CLI colocou**: o comando usado, a cena completa já resolvida (posição, escala, movimento, rolagem,
câmera, transição e camadas de fundo de cada shot), mais a linha do tempo, os personagens e os fundos usados. Para o ajuste fino:

```bash
python -m spriteforge resultado inspect dist/jornada.resultado          # resumo
# edite o bloco "cena" no arquivo (ex.: x, y, scale, duration, velocity, fit...) e depois:
python -m spriteforge resultado render dist/jornada.resultado --forcar  # gera o vídeo de novo
python -m spriteforge resultado render dist/jornada.resultado --saida dist/v2.mp4
```

O `.resultado` que você editou nunca é sobrescrito. `sequence` é o caminho rápido; para vários personagens, shots, parallax,
câmera e transições, use um manifesto `.scene.json` com `scene init`, `scene validate` e `scene render`. Exemplo em
`cli/examples/cena.scene.json`, schema em `cli/schema/scene.schema.json` e a referência completa em `cli/README.md`.
