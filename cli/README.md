# SpriteForge

SpriteForge é uma ferramenta híbrida para animação procedural e empacotamento de sprites. A GUI desktop em PySide6 e a CLI headless consomem o mesmo Core Engine: um projeto salvo pela interface produz exatamente os mesmos frames quando é compilado pelo terminal.

## Stack

- Python 3.11+
- Pillow para composição, transformações e exportação de imagens
- NumPy para a deformação senoidal (sway)
- PySide6/Qt para a GUI dark mode
- Typer para a CLI
- Pytest para os testes

OpenCV não é necessário: o pipeline usa apenas Pillow e NumPy, o que reduz o tamanho da instalação e mantém o modo headless simples.

## Árvore do projeto

```text
.
├── pyproject.toml
├── requirements.txt
├── README.md
├── schema/
│   └── sforge.schema.json
├── spriteforge/
│   ├── __init__.py
│   ├── __main__.py
│   ├── cli.py
│   ├── core/
│   │   ├── __init__.py
│   │   ├── animation.py       # easing, interpolação e presets
│   │   ├── engine.py          # fachada compartilhada GUI/CLI
│   │   ├── errors.py
│   │   ├── exporter.py        # atlas + JSON, GIF e sequência PNG
│   │   ├── models.py          # dataclasses e validação do projeto
│   │   ├── project.py         # leitura, escrita e paths relativos
│   │   └── renderer.py        # cache, pivô, transformações e composição
│   └── gui/
│       ├── __init__.py
│       ├── app.py             # QApplication e tema escuro
│       ├── main_window.py     # orquestração e ações de arquivo
│       ├── panels.py          # assets e propriedades/exportação
│       ├── timeline.py        # thumbnails e gerador de keyframes
│       ├── utils.py           # conversão Pillow → Qt
│       └── viewport.py        # canvas, zoom/pan e playback
├── examples/
│   ├── assets/
│   │   ├── background.png
│   │   ├── cape.png
│   │   ├── hero.png
│   │   └── shadow.png
│   ├── create_example.py
│   └── hero.sforge
└── tests/
    ├── __init__.py
    ├── test_cli.py
    └── test_core.py
```

## Instalação

### Linux/macOS

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -e ".[gui,dev]"
```

### Windows (PowerShell)

```powershell
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[gui,dev]"
```

O extra `gui` instala o Qt. Para uma máquina exclusivamente headless, instale somente o núcleo e a CLI:

```bash
pip install -e .
```

Também é possível usar o `requirements.txt`:

```bash
pip install -r requirements.txt
pip install -e . --no-deps
```

## Abrir a GUI

```bash
spriteforge-gui
# ou
spriteforge gui
```

Na GUI:

1. Arraste PNGs para **Assets** ou clique em **Importar**.
2. Use os checkboxes para visibilidade e **Subir Z/Descer Z** para a composição.
3. Selecione uma camada e ajuste posição, pivô, escala, rotação, opacidade e sway em **Propriedades → Camada**.
4. Escolha o fundo de simulação no viewport. **Ignorar na exportação** controla `background.include_in_export`.
5. Defina frames, escolha um preset e clique em **Gerar keyframes**. O botão de keyframe também pode ser usado manualmente no frame atual.
6. Configure o formato em **Propriedades → Exportação**.
7. Clique em **Salvar Projeto (.sforge)**. Assets externos são copiados para `assets/` ao lado do projeto e os caminhos ficam relativos.
8. Use **Exportar agora** ou feche a GUI e execute o mesmo projeto pela CLI.

## Exemplo real via terminal

O repositório inclui um personagem com capa, sway, flutuação, cenário de preview e uma sombra marcada como `preview_only`.

```bash
# Regenera os assets e o projeto de exemplo, se desejar
python examples/create_example.py

# Sprite sheet + metadados em examples/dist/
spriteforge build examples/hero.sforge

# Sobrescreve a saída
spriteforge build examples/hero.sforge --output ./dist/

# Reutiliza a animação com outro conjunto de imagens
spriteforge build examples/hero.sforge \
  --input ./novos_sprites/ \
  --output ./dist/

# GIF de teste com FPS sobrescrito
spriteforge preview examples/hero.sforge --fps 12 --out preview.gif

# Recompila ao salvar o .sforge ou qualquer imagem monitorada
spriteforge watch examples/hero.sforge --output ./dist/

# Ajuda e versão
spriteforge --help
spriteforge version
```

No `--input`, o SpriteForge procura primeiro o caminho relativo original dentro da nova pasta e depois um arquivo com o mesmo basename. Por exemplo, `assets/hero.png` pode ser substituído por `novos_sprites/assets/hero.png` ou `novos_sprites/hero.png`.

`--output` relativo é resolvido a partir do diretório atual do terminal. Sem `--output`, `export.output_dir` é resolvido a partir da pasta do `.sforge`.

O modo `watch` usa polling de mtime/tamanho a cada 0,75 s (configurável com `--interval`) e não exige uma dependência adicional de filesystem.

## Schema `.sforge`

O arquivo é JSON UTF-8, versionado com `version: 1`. O schema formal está em [`schema/sforge.schema.json`](schema/sforge.schema.json). Este é um exemplo completo mínimo com uma camada e dois keyframes:

```json
{
  "version": 1,
  "name": "Hero idle",
  "canvas": {"width": 96, "height": 96},
  "fps": 12,
  "frame_count": 12,
  "loop": true,
  "background": {
    "mode": "checker",
    "color": "#252a34",
    "image": null,
    "include_in_export": false,
    "checker_size": 16,
    "fit": "cover"
  },
  "layers": [
    {
      "id": "hero",
      "name": "Herói",
      "path": "assets/hero.png",
      "visible": true,
      "z_index": 0,
      "preview_only": false,
      "anchor": {"x": 0.5, "y": 0.5},
      "position": {"x": 48.0, "y": 52.0},
      "scale": {"x": 1.0, "y": 1.0},
      "rotation": 0.0,
      "opacity": 1.0,
      "sway": {
        "enabled": false,
        "amplitude": 4.0,
        "frequency": 1.0,
        "phase": 0.0,
        "vertical_phase": 0.0
      },
      "keyframes": [
        {
          "frame": 0,
          "position": {"x": 48.0, "y": 52.0},
          "scale": {"x": 1.0, "y": 1.0},
          "rotation": 0.0,
          "opacity": 1.0,
          "easing": "ease_in_out"
        },
        {
          "frame": 11,
          "position": {"x": 48.0, "y": 42.0},
          "scale": {"x": 1.05, "y": 0.95},
          "rotation": 4.0,
          "opacity": 0.9,
          "easing": "ease_in_out"
        }
      ]
    }
  ],
  "export": {
    "format": "sheet",
    "output_dir": "dist",
    "name": "hero",
    "padding": 2,
    "max_atlas_width": 2048,
    "max_atlas_height": 2048,
    "columns": 0
  }
}
```

### Regras dos campos

- `canvas.width/height`: dimensões de cada frame em pixels.
- `fps`: de 1 a 240; também define a duração dos frames no GIF e no JSON.
- `frame_count`: quantidade de frames renderizados, numerados internamente de `0` a `frame_count - 1`.
- `layers[].path`: relativo ao `.sforge` quando o projeto é salvo; caminhos absolutos também são aceitos ao editar manualmente.
- `anchor`: pivô normalizado entre 0 e 1. `0.5, 0.5` é o centro; `0.5, 1.0` é a base central.
- `position`: posição do pivô no canvas, não o canto superior esquerdo da imagem.
- `scale`: escala local; valores negativos espelham o sprite.
- `preview_only`: renderiza no viewport, mas é ignorado em builds e previews exportados.
- `background.mode`: `checker`, `solid` ou `image`; `fit` aceita `cover`, `contain` e `stretch`.
- `background.include_in_export`: quando `false`, o fundo é apenas simulação e o PNG/atlas mantém alpha.
- `keyframes[].easing`: easing do segmento que começa naquele keyframe; aceita `linear`, `ease_in`, `ease_out` e `ease_in_out`.
- `sway.frequency`: ciclos por segundo; `phase` e `vertical_phase` estão em radianos.
- `export.format`: `sheet`, `gif` ou `frames`.
- `export.columns`: `0` calcula uma grade próxima de quadrada; um valor positivo força o número de colunas, limitado pelo atlas máximo.

## Formatos de saída

### Sprite sheet

Gera `<nome>.png` e `<nome>.json`. O JSON contém dimensões do atlas, FPS, duração, loop, colunas, linhas e um item por frame com `x`, `y`, `width`, `height` e `duration_ms`. O padding é aplicado entre células, sem borda externa.

### GIF

Gera `<nome>.gif` com transparência de 1 bit (limitação do formato GIF), duração baseada em FPS e loop infinito quando `loop: true`.

### Sequência PNG

Gera `<nome>_0001.png`, `<nome>_0002.png`, etc., mais `<nome>.json` com os arquivos e metadados de cada frame.

## Uso do Core Engine em Python

```python
from spriteforge import SpriteForgeEngine, load_project

project = load_project("examples/hero.sforge")
engine = SpriteForgeEngine(project)
frame_rgba = engine.render_frame(0)  # preview, inclui o fundo de simulação
result = engine.export(output_dir="dist", format_name="sheet")
print(result.primary_file)
```

A GUI e a CLI não duplicam regras de interpolação ou composição: ambas chamam `SpriteForgeEngine`.

## Testes e validação

```bash
pytest
python -m compileall -q spriteforge

# Smoke test da GUI em Linux sem display
QT_QPA_PLATFORM=offscreen python -c \
  "import sys; from PySide6.QtWidgets import QApplication; from spriteforge.gui.main_window import MainWindow; app=QApplication(sys.argv); w=MainWindow(); w.show(); app.processEvents(); print('GUI OK'); w.close()"
```

Os testes cobrem round-trip do `.sforge`, interpolação, presets, fundo transparente, camadas `preview_only`, atlas, GIF, sequência, override de assets, sway, rotação e comandos CLI.

## Pipeline: editor web → vídeo (comando `render`)

O comando `render` lê o **JSON salvo pelo editor web** (botão Salvar no app ou no `INICIAR.html`) e renderiza **personagem + movimento + cenário rolante**, exportando vídeo ou imagens animadas.

### Personagem + movimento + cenário grande rolando (MP4)

```bash
python -m spriteforge render projeto.json \
  --personagem Herói --movimento Idle \
  --fundo cenario-grande.png --fundo-vx -48 --fundo-loop \
  --ignorar-assets Cenário \
  --segundos 5 --escala 4 --saida video.mp4
```

- `--fundo`: imagem de cenário desenhada atrás do personagem. Pode ser **bem grande**; `--fundo-vx`/`--fundo-vy` movem o cenário em px/s (coordenadas do canvas), criando a ilusão de movimento. `--fundo-loop` repete a imagem em mosaico para rolagem infinita.
- `--ignorar-assets Cenário`: remove o cenário estático que estava no projeto do editor, para não cobrir o cenário rolante.
- `--escala 4`: canvas 96×96 sai em 384×384.
- MP4 não tem transparência: áreas vazias são preenchidas com `--cor-fundo` (padrão `#000000`).

### Só o personagem, com fundo transparente (WebM)

```bash
python -m spriteforge render projeto.json \
  --sem-fundo --ignorar-assets Cenário \
  --escala 4 --saida personagem.webm
```

WebM (VP9) preserva o canal alfa. Também dá para exportar `--saida personagem.apng`, `.gif` ou `--formato frames --saida pasta/` para uma sequência de PNGs transparentes.

### Opções úteis

- `--personagem`/`-p` e `--movimento`/`-m`: nome ou ID; sem eles, usa o primeiro de cada.
- `--segundos`/`-d`: duração; padrão é um loop do movimento. `--fps`: FPS de saída; padrão é o FPS do movimento.
- `--assets-dir`: pasta base para localizar imagens referenciadas por caminho (padrão: pasta do JSON). Imagens embutidas como data URL (padrão do `INICIAR.html`) funcionam sem arquivos externos.
- Vídeo usa **ffmpeg**: o comando procura no PATH e, se não achar, usa o binário do pacote `imageio-ffmpeg` (já listado em `requirements.txt`).

### Exemplo pronto

```bash
python examples/make_web_example.py /tmp/exemplo
python -m spriteforge render /tmp/exemplo/hero.json \
  --fundo /tmp/exemplo/cenario-grande.png --fundo-vx -48 --fundo-loop \
  --ignorar-assets Cenário --segundos 2 --escala 4 -o /tmp/exemplo/video.mp4
```


## Compatibilidade com o editor web novo (v5)

O comando `render` (e o `WebRenderer`) agora entende:

- **Rig / articulações**: peças ligadas a um pai são resolvidas como no editor (`resolve_world_transforms`, porte do `rig.ts`). Projetos antigos sem rig continuam renderizando igual.
- **Arquivos `.sprite`** (`personagens/*.sprite`, `animacoes-padrao/*.sprite`): podem ser passados no lugar do JSON do editor.

## Sequências automáticas: `sequence` e `.scene.json`

O comando `render` continua ideal para um único clipe. Para uma animação completa, use `sequence`: ele encadeia movimentos já salvos no `.sprite`, aplica duração por clipe, cria fades e faz o cenário se mover automaticamente nos movimentos de locomoção (`Caminhada`, `Walk`, `Corrida`, `Run`, etc.).

### Uma linha, sem editar JSON

```bash
# Descobre os movimentos disponíveis no personagem
python -m spriteforge moves cartunesco

# Idle por 2 s, Caminhada por 4 s, cenário com parallax e MP4 final
python -m spriteforge sequence cartunesco \
  --movimentos "Idle:2,Caminhada:4" \
  --fundo ../demo/assets/cenario_full.png \
  --fundo-vx -8 --fundo-loop \
  --largura 320 --altura 180 --fps 12 --escala 2 \
  --saida dist/jornada.mp4
```

O personagem é dimensionado automaticamente para caber no canvas. Use `--escala-personagem` para definir uma escala absoluta. `--escala` controla somente a resolução final. Nos clipes de locomoção, o ator atravessa uma pequena distância e o fundo se desloca no sentido contrário; `--fundo-vx` adiciona uma velocidade contínua ao cenário. Use `--sem-fundo` para gerar WebM/APNG/PNG com alpha, sem cenário.

Para salvar também o roteiro gerado e reutilizá-lo em outras execuções:

```bash
python -m spriteforge sequence personagem.sprite \
  --movimentos "Idle:2,Caminhada:4" \
  --fundo cenario.png --manifest cena.scene.json \
  --saida dist/cena.mp4

python -m spriteforge scene validate cena.scene.json
python -m spriteforge scene render cena.scene.json --forcar
```

`--dry-run --json` resolve todo o plano sem gravar nada, útil para scripts e CI. `--json` em uma execução normal devolve os arquivos gerados em JSON. A saída existente só é substituída com `--forcar`.

### Criar um roteiro editável

```bash
python -m spriteforge scene init personagem.sprite \
  --fundo cenario.png --output cena.scene.json

# Valida assets, personagens, movimentos, transições e paths antes do render
python -m spriteforge scene validate cena.scene.json --json

# Renderiza o roteiro inteiro
python -m spriteforge scene render cena.scene.json --saida dist/cena.webm
```

O exemplo completo está em [`examples/cena.scene.json`](examples/cena.scene.json), e o schema formal em [`schema/scene.schema.json`](schema/scene.schema.json).

### Vários personagens e shots

Um `.scene.json` tem quatro blocos principais:

- `cast`: personagens reutilizáveis. Cada item aponta para um `.sprite` ou JSON do editor e pode escolher `character`, escala, posição, âncora e assets ignorados.
- `background`/`backgrounds`: cor e camadas de imagem. Cada camada aceita `parallax`, `velocity`, `offset`, `repeat`, `fit`, `scale` e `opacity`.
- `shots`: a linha do tempo. Cada shot tem duração, atores, movimentos, deslocamento, câmera e transição.
- `output`: destino, formato e escala padrão. Paths do manifesto são relativos ao próprio arquivo.

Exemplo com dois atores no mesmo shot:

```json
{
  "format": "spriteforge.scene",
  "version": 1,
  "name": "Encontro",
  "canvas": {"width": 640, "height": 360},
  "fps": 12,
  "cast": {
    "heroi": {"source": "sprites/heroi.sprite", "x": 220, "y": 330},
    "guia": {"source": "sprites/guia.sprite", "x": 420, "y": 330, "scale": 0.8}
  },
  "background": {
    "color": "#101827",
    "layers": [
      {"src": "cenarios/ceu.png", "parallax": 0.15, "repeat": true},
      {"src": "cenarios/montanhas.png", "parallax": 0.45, "repeat": true},
      {"src": "cenarios/chao.png", "parallax": 1, "repeat": true}
    ]
  },
  "shots": [
    {
      "id": "chegada",
      "duration": 3,
      "autoScroll": true,
      "actors": [
        {
          "cast": "heroi",
          "animation": "Caminhada",
          "driveBackground": true,
          "move": {"from": {"x": 120, "y": 330}, "to": {"x": 250, "y": 330}}
        },
        {"cast": "guia", "animation": "Idle", "flip": true, "z": 2}
      ],
      "camera": {"from": {"zoom": 1}, "to": {"zoom": 1.08}, "easing": "ease_in_out"},
      "transition": {"type": "fade", "duration": 0.4}
    }
  ]
}
```

`x`/`y` usam a âncora do ator, por padrão a base central (`[0.5, 1]`). `z` define a ordem entre atores. `move` interpola posição com `linear`, `ease_in`, `ease_out` ou `ease_in_out`. `autoScroll` usa o ator com `driveBackground` para deslocar as camadas no sentido inverso ao deslocamento; `parallax: 0` não reage ao deslocamento do ator e `parallax: 1` acompanha todo o deslocamento. `velocity` é independente e continua movendo a camada mesmo com parallax zero.

A câmera aceita `x`, `y` e `zoom` em `from`/`to`. A transição atual é `cut` ou `fade`. O resultado é determinístico: o mesmo manifesto, assets e FPS produzem os mesmos frames.

### Formatos e metadados

`scene render` e `sequence` exportam `mp4`, `webm`, `apng`, `gif` ou `frames`. MP4/WebM usam ffmpeg; WebM preserva transparência quando a cena não tem fundo opaco. Toda exportação grava um arquivo `.resultado` ao lado (`dist/video.resultado`, ou `cena.resultado` dentro da pasta de frames) com tudo o que foi colocado na cena — veja a seção "Arquivo `.resultado`" abaixo.

### Limites atuais do pipeline

O motor de cenas não inventa movimentos que não existem no `.sprite`: ele reutiliza os clipes e o rig. Para uma suíte de produção completa, as próximas camadas são biblioteca de movimentos mais ampla, blending/IK entre clipes, áudio e legendas na timeline, e fila distribuída para renders longos. O manifesto já separa essas responsabilidades sem prender o projeto a uma interface gráfica.

## Pastas `personagens/` e `fundos/`

A CLI procura a raiz do projeto (a pasta que contém `personagens/` ou `fundos/`, a partir do diretório atual ou da variável `SPRITEFORGE_RAIZ`).
Assim `sequence`, `moves`, `scene init` e `render` aceitam o **nome** do personagem (`cartunesco` = `personagens/cartunesco.sprite`) e
`--fundo` aceita o nome de um vídeo de `fundos/` (`praia` = `fundos/praia.mp4`). Caminhos completos continuam funcionando.

```bash
python -m spriteforge personagens [--json]   # .sprite da pasta, com peças, imagens e movimentos
python -m spriteforge fundos [--json]        # vídeos da pasta, com tamanho, FPS e duração
```

### Fundo em vídeo (.mp4)

`--fundo praia` (ou `"src": "praia.mp4"` numa camada de `.scene.json`) usa um vídeo como fundo: o quadro certo é escolhido pelo tempo
da cena e o vídeo **repete** quando acaba (`"loop": false` na camada para congelar no último quadro). Aceita `.mp4`, `.webm`, `.mov`, `.m4v`; o áudio é
ignorado. `fit`, `scale`, `opacity`, `offset`, `parallax` e `velocity` valem como nas imagens. Sem `--fundo`, a CLI usa o fundo em vídeo escolhido
para o personagem no editor. O comando `render` (clipe único) só aceita imagem como fundo; para vídeo use `sequence`.

## Arquivo `.resultado`

`sequence`, `scene render` e `render` gravam `<saida>.resultado`: um JSON (`"format": "spriteforge.resultado"`) com tudo o que a CLI decidiu.

| Bloco | O que tem | Edita? |
|---|---|---|
| `comando`, `argumentos` | como o vídeo foi gerado | não |
| `saida` | arquivo, formato, escala, FPS, tamanho, quadros, duração | não |
| `cena` | a cena inteira **já resolvida**: elenco (escala, posição, âncora), shots (duração, atores com `x`, `y`, `scale`, `rotation`, `flip`, `z`, `move`, `animation`), `scroll`, `camera`, `transition` e camadas de fundo | **sim** |
| `parametros` | (só `tipo: "render"`) todas as opções do `render` | **sim** |
| `linha_do_tempo` | início/fim e quadros de cada shot, posições inicial e final, rolagem | consulta |
| `personagens`, `fundos` | peças (e quantas imagens cada uma tem), movimentos, vídeos usados | consulta |

Caminhos dentro do arquivo são relativos à pasta do `.resultado`.

```bash
python -m spriteforge resultado inspect dist/jornada.resultado [--json]
python -m spriteforge resultado render  dist/jornada.resultado --forcar            # usa os valores editados
python -m spriteforge resultado render  dist/jornada.resultado -o dist/v2.mp4 -f mp4 -s 2
```

`resultado render` nunca sobrescreve o `.resultado` que você editou; para um vídeo novo ele grava um `.resultado` novo ao lado dele.
