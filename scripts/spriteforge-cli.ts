#!/usr/bin/env tsx

import { existsSync } from 'node:fs'
import { mkdir, readFile, readdir, writeFile } from 'node:fs/promises'
import { basename, dirname, extname, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

import type { Character, Project } from '../components/spriteforge/types'
import { makeDefaultProject, normalizeProject } from '../components/spriteforge/utils'
import {
  applySpriteAnimations,
  createSpriteFile,
  makeSpriteLibraryEntry,
  parseSpriteFile,
  serializeSpriteFile,
  slugifySpriteName,
  SPRITE_FORMAT,
  SPRITE_SLOTS,
  type SpriteLibraryEntry,
  type SpriteFile,
  type SpriteSlot,
  validateSpriteFile,
} from '../lib/sprite-format'
import { drawSpritesheet, getSheetLayout } from '../lib/render-spritesheet'

// A raiz vem do local do script, não da pasta de onde o comando foi chamado.
const projectRoot = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const libraryDirectory = join(projectRoot, 'personagens')
const backgroundsDirectory = join(projectRoot, 'fundos')
const libraryIndexPath = join(libraryDirectory, 'index.json')
const defaultAnimationsDirectory = join(projectRoot, 'animacoes-padrao')

type Options = Record<string, string | boolean>

function parseArguments(args: string[]): { positionals: string[]; options: Options } {
  const positionals: string[] = []
  const options: Options = {}
  for (let index = 0; index < args.length; index += 1) {
    const argument = args[index]
    if (!argument.startsWith('--')) {
      positionals.push(argument)
      continue
    }
    const key = argument.slice(2)
    const next = args[index + 1]
    if (next && !next.startsWith('--')) {
      options[key] = next
      index += 1
    } else {
      options[key] = true
    }
  }
  return { positionals, options }
}

function optionString(options: Options, name: string): string | undefined {
  const value = options[name]
  return typeof value === 'string' ? value : undefined
}

function requiredPositional(positionals: string[], index: number, label: string): string {
  const value = positionals[index]
  if (!value) throw new Error(`Informe ${label}. Use "pnpm sprite help" para ver os exemplos.`)
  return value
}

async function readSprite(path: string): Promise<SpriteFile> {
  try {
    return parseSpriteFile(await readFile(path, 'utf8'))
  } catch (error) {
    if (error instanceof Error && 'code' in error && error.code === 'ENOENT') {
      throw new Error(`Arquivo não encontrado: ${path}`)
    }
    throw error
  }
}

async function writeSprite(path: string, sprite: SpriteFile, force = false): Promise<void> {
  const errors = validateSpriteFile(sprite)
  if (errors.length) {
    throw new Error(`Nada foi gravado, o .sprite ficaria inválido:\n${errors.map((error) => `- ${error}`).join('\n')}`)
  }
  if (!force && existsSync(path)) throw new Error(`O arquivo ${path} já existe. Use --force para substituí-lo.`)
  await mkdir(dirname(path), { recursive: true })
  await writeFile(path, serializeSpriteFile(sprite), 'utf8')
}

function mimeType(path: string): string {
  const extension = extname(path).toLowerCase()
  return ({
    '.png': 'image/png',
    '.jpg': 'image/jpeg',
    '.jpeg': 'image/jpeg',
    '.gif': 'image/gif',
    '.webp': 'image/webp',
    '.svg': 'image/svg+xml',
    '.avif': 'image/avif',
  } as Record<string, string>)[extension] ?? 'application/octet-stream'
}

async function embedSource(src: string, baseDirectory: string): Promise<string> {
  if (src.startsWith('data:')) return src
  const cleanSource = src.split('?')[0]
  const path = cleanSource.startsWith('/')
    ? join(projectRoot, 'public', cleanSource.replace(/^\/+/, ''))
    : resolve(baseDirectory, cleanSource)
  const contents = await readFile(path)
  return `data:${mimeType(path)};base64,${contents.toString('base64')}`
}

async function embedCharacter(character: Character, baseDirectory: string): Promise<Character> {
  const assets = await Promise.all(
    character.assets.map(async (asset) => ({
      ...asset,
      src: await embedSource(asset.src, baseDirectory),
      ...(asset.variants?.length
        ? { variants: await Promise.all(asset.variants.map(async (variant) => ({ ...variant, src: await embedSource(variant.src, baseDirectory) }))) }
        : {}),
    })),
  )
  const background = {
    ...character.background,
    imageSrc: character.background.imageSrc
      ? await embedSource(character.background.imageSrc, baseDirectory)
      : null,
  }
  return { ...character, assets, background }
}

/** Aceita um caminho ou o nome de um personagem instalado na biblioteca. */
function resolveSpritePath(value: string): string {
  if (existsSync(value)) return resolve(value)
  const installed = join(libraryDirectory, `${slugifySpriteName(value.replace(/\.sprite$/i, ''))}.sprite`)
  if (!existsSync(installed)) throw new Error(`Personagem não encontrado: ${value}. Use "pnpm sprite list".`)
  return installed
}

function safeFileName(value: string): string {
  return value.trim().replace(/[^\p{L}\p{N}_-]+/gu, '_') || 'animacao'
}

/** Grava um spritesheet PNG transparente e um JSON por animação. */
async function exportAnimations(sprite: SpriteFile, names: string[], prefix: string, directory: string, force: boolean): Promise<void> {
  const { createCanvas, loadImage } = await import('@napi-rs/canvas')
  const { character } = sprite
  const selected = names.length
    ? names.map((name) => {
        const found = character.animations.find((item) => item.name.toLowerCase() === name.toLowerCase())
        if (!found) throw new Error(`Animação "${name}" não existe. Disponíveis: ${character.animations.map((item) => item.name).join(', ')}.`)
        return found
      })
    : character.animations

  const outputs = selected.map((animation) => {
    const base = `${prefix}-${safeFileName(animation.name)}`
    return { animation, base, png: join(directory, `${base}.png`), json: join(directory, `${base}.json`) }
  })
  if (new Set(outputs.map((item) => item.base.toLowerCase())).size !== outputs.length) {
    throw new Error('Duas animações geram o mesmo nome de arquivo. Renomeie uma delas.')
  }
  // Confere tudo antes de gravar, para não deixar uma exportação pela metade.
  const existing = outputs.flatMap((item) => [item.png, item.json]).find((path) => existsSync(path))
  if (existing && !force) throw new Error(`O arquivo ${existing} já existe. Use --force para substituí-lo.`)

  const images = await Promise.all(
    character.assets.map((asset) =>
      Promise.all(
        [asset.src, ...(asset.variants ?? []).map((variant) => variant.src)].map(async (src) => {
          const source = await embedSource(src, projectRoot)
          return loadImage(Buffer.from(source.slice(source.indexOf(',') + 1), 'base64'))
        }),
      ),
    ),
  )
  await mkdir(directory, { recursive: true })
  for (const { animation, base, png, json } of outputs) {
    const layout = getSheetLayout(character, animation)
    const canvas = createCanvas(layout.width, layout.height)
    drawSpritesheet(canvas.getContext('2d'), character, animation, images)
    await writeFile(png, await canvas.encode('png'))
    const metadata = {
      image: `${base}.png`,
      character: sprite.name,
      animation: animation.name,
      fps: animation.fps,
      loop: animation.loop,
      frameWidth: character.canvasWidth,
      frameHeight: character.canvasHeight,
      columns: layout.columns,
      rows: layout.rows,
      frameCount: layout.frames.length,
      frames: layout.frames,
    }
    await writeFile(json, `${JSON.stringify(metadata, null, 2)}\n`, 'utf8')
    console.log(`${animation.name}: ${png} (${layout.frames.length} frames) + ${base}.json`)
  }
}

async function buildLibraryEntries(): Promise<SpriteLibraryEntry[]> {
  if (!existsSync(libraryDirectory)) return []
  const files = (await readdir(libraryDirectory)).filter((file) => file.endsWith('.sprite')).sort()
  return Promise.all(files.map(async (file) => makeSpriteLibraryEntry(await readSprite(join(libraryDirectory, file)), file)))
}

async function updateLibraryIndex(): Promise<SpriteLibraryEntry[]> {
  const sprites = await buildLibraryEntries()
  await mkdir(libraryDirectory, { recursive: true })
  await writeFile(libraryIndexPath, `${JSON.stringify({ version: 1, sprites }, null, 2)}\n`, 'utf8')
  return sprites
}

/** Lê um .sprite ou projeto JSON para o add. Aqui o personagem ainda pode não ter animações. */
async function readNewCharacter(path: string, selector?: string): Promise<SpriteFile> {
  const data = JSON.parse(await readFile(path, 'utf8'))
  const isSprite = data?.format === SPRITE_FORMAT
  const project = normalizeProject(isSprite ? { version: 1, characters: [data.character] } : (data as Project))
  const character = selector
    ? project.characters.find((candidate) => candidate.id === selector || candidate.name.toLowerCase() === selector.toLowerCase())
    : project.characters[0]
  if (!character) throw new Error(`Personagem não encontrado: ${selector}`)
  if (!selector && project.characters.length > 1) {
    throw new Error(`O projeto tem vários personagens. Escolha com --character: ${project.characters.map((item) => item.name).join(', ')}.`)
  }
  if (!character.basePose && !character.animations[0]?.frames[0]) {
    throw new Error(`${character.name} não tem pose base. Salve ao menos um frame com o personagem montado.`)
  }
  const portable = await embedCharacter(character, dirname(resolve(path)))
  return createSpriteFile(portable, isSprite ? data.bindings : undefined)
}

/**
 * Aplica todos os .sprite de animacoes-padrao. Uma animação própria com mais de um frame
 * é preservada; uma de um frame só (como o Idle vazio do editor) recebe a padrão.
 */
async function applyDefaultAnimations(target: SpriteFile, replace: boolean): Promise<SpriteFile> {
  const files = existsSync(defaultAnimationsDirectory)
    ? (await readdir(defaultAnimationsDirectory)).filter((file) => file.endsWith('.sprite')).sort()
    : []
  if (!files.length) throw new Error(`Nenhuma animação padrão em ${defaultAnimationsDirectory}.`)

  const own = new Set(replace ? [] : target.character.animations.filter((item) => item.frames.length > 1).map((item) => item.name))
  let result = target
  for (const file of files) {
    const source = await readSprite(join(defaultAnimationsDirectory, file))
    const names = source.character.animations.map((item) => item.name).filter((name) => !own.has(name))
    const kept = source.character.animations.map((item) => item.name).filter((name) => own.has(name))
    if (kept.length) console.log(`Mantidas as animações próprias: ${kept.join(', ')} (use --replace-animations para trocar).`)
    if (!names.length) continue
    const missing = SPRITE_SLOTS.filter((slot) => source.bindings[slot] && !target.bindings[slot])
    if (missing.length) console.log(`Aviso (${file}): peças sem vínculo ficam paradas: ${missing.join(', ')}.`)
    result = applySpriteAnimations(source, result, names)
  }
  return result
}

function animationNames(options: Options): string[] | undefined {
  const value = optionString(options, 'animations')
  return value ? value.split(',').map((name) => name.trim()).filter(Boolean) : undefined
}

function outputPath(options: Options, fallback: string): string {
  return resolve(optionString(options, 'output') ?? fallback)
}

function printSummary(sprite: SpriteFile, path: string): void {
  console.log(`\n${sprite.name}`)
  console.log(`  Arquivo: ${path}`)
  console.log(`  Canvas: ${sprite.character.canvasWidth} × ${sprite.character.canvasHeight}`)
  console.log(`  Assets: ${sprite.character.assets.length}`)
  console.log(`  Vínculos: ${Object.keys(sprite.bindings).length}`)
  for (const animation of sprite.character.animations) {
    console.log(`  - ${animation.name}: ${animation.frames.length} frames, ${animation.fps} FPS${animation.loop ? ', loop' : ''}`)
  }
}

function printHelp(): void {
  console.log(`SpriteForge CLI — personagens e animações em arquivos .sprite

Uso:
  pnpm sprite <comando> [argumentos] [opções]

Comandos:
  add <projeto.json|arquivo.sprite> Empacota, aplica as animações padrão e instala
  export <nome|arquivo.sprite>      Gera spritesheet PNG + JSON das animações
  list                              Lista os personagens da pasta personagens/
  fundos                            Lista os vídeos .mp4 da pasta fundos/
  inspect <arquivo.sprite>          Mostra assets, vínculos e animações
  validate <arquivo...>             Valida um ou mais arquivos .sprite
  pack <projeto.json>               Empacota um personagem com imagens incorporadas
  install <arquivo.sprite>          Instala o personagem em personagens/
  apply <origem> <destino>          Copia animações entre rigs usando os vínculos
  bind <arquivo.sprite>             Define vínculos semânticos manualmente
  unpack <arquivo.sprite>           Converte o personagem para spriteforge.json
  reindex                           Atualiza personagens/index.json
  seed                              Restaura o personagem de exemplo na biblioteca

Opções:
  --character <nome|id>             Seleciona o personagem no pack
  --animations <Idle,Caminhada>     Seleciona animações no apply
  --bindings <slot=asset,...>       Define vínculos no bind
  --output <caminho>                Define o destino (no export, é uma pasta; padrão: export)
  --animation <Idle,Caminhada>      No export, escolhe animações (padrão: todas)
  --name <slug>                     Define o nome do arquivo no install
  --force                           Permite substituir o destino
  --replace-animations              No add, troca animações próprias de mesmo nome

Animações padrão: todo .sprite dentro de animacoes-padrao/ é aplicado pelo add.

Exemplos:
  pnpm sprite export heroi --animation Caminhada --output saida
  pnpm sprite add spriteforge.json --character "Herói"
  pnpm sprite pack spriteforge.json --character "Herói" --output heroi.sprite
  pnpm sprite install heroi.sprite
  pnpm sprite apply personagens/cartunesco.sprite heroi.sprite --animations Idle,Caminhada --output heroi-animado.sprite
  pnpm sprite bind heroi.sprite --bindings torso=corpo,head=cabeca --output heroi-vinculado.sprite
  pnpm sprite list

Slots disponíveis: ${SPRITE_SLOTS.join(', ')}`)
}

async function main(): Promise<void> {
  const [command = 'help', ...args] = process.argv.slice(2)
  const { positionals, options } = parseArguments(args)
  const force = options.force === true

  switch (command) {
    case 'help':
    case '--help':
    case '-h':
      printHelp()
      return

    case 'list': {
      const sprites = await buildLibraryEntries()
      if (!sprites.length) {
        console.log('Nenhum .sprite instalado. Use "pnpm sprite install <arquivo.sprite>".')
        return
      }
      for (const sprite of sprites) {
        console.log(`${sprite.name} (${sprite.file})`)
        console.log(`  ${sprite.assetCount} assets · ${sprite.animations.map((animation) => animation.name).join(', ')}`)
      }
      return
    }

    case 'inspect': {
      const path = requiredPositional(positionals, 0, 'o arquivo .sprite')
      const sprite = await readSprite(path)
      printSummary(sprite, path)
      console.log('  Mapa de vínculos:')
      for (const slot of SPRITE_SLOTS) {
        const assetId = sprite.bindings[slot]
        if (!assetId) continue
        const asset = sprite.character.assets.find((candidate) => candidate.id === assetId)
        console.log(`    ${slot}: ${asset?.name ?? assetId} (${assetId})`)
      }
      return
    }

    case 'validate': {
      if (!positionals.length) throw new Error('Informe ao menos um arquivo .sprite.')
      for (const path of positionals) {
        const sprite = await readSprite(path)
        console.log(`OK ${path} — ${sprite.name}, ${sprite.character.animations.length} animações`)
      }
      return
    }

    case 'pack': {
      const projectPath = requiredPositional(positionals, 0, 'o projeto JSON')
      const project = normalizeProject(JSON.parse(await readFile(projectPath, 'utf8')) as Project)
      const selector = optionString(options, 'character')
      const character = selector
        ? project.characters.find((candidate) => candidate.id === selector || candidate.name.toLowerCase() === selector.toLowerCase())
        : project.characters[0]
      if (!character) throw new Error(`Personagem não encontrado: ${selector}`)
      const portable = await embedCharacter(character, dirname(resolve(projectPath)))
      const sprite = createSpriteFile(portable)
      const destination = outputPath(options, `${slugifySpriteName(character.name)}.sprite`)
      await writeSprite(destination, sprite, force)
      printSummary(sprite, destination)
      return
    }

    case 'install': {
      const sourcePath = requiredPositional(positionals, 0, 'o arquivo .sprite')
      const sprite = await readSprite(sourcePath)
      const filename = `${slugifySpriteName(optionString(options, 'name') ?? sprite.name)}.sprite`
      const destination = join(libraryDirectory, filename)
      await writeSprite(destination, sprite, force)
      await updateLibraryIndex()
      console.log(`Instalado: ${sprite.name} → personagens/${filename}`)
      console.log('O personagem e suas animações já estão disponíveis na biblioteca do editor.')
      return
    }

    case 'add': {
      const inputPath = requiredPositional(positionals, 0, 'o projeto JSON ou .sprite do personagem')
      const character = await readNewCharacter(inputPath, optionString(options, 'character'))
      const sprite = await applyDefaultAnimations(character, options['replace-animations'] === true)
      const filename = `${slugifySpriteName(optionString(options, 'name') ?? sprite.name)}.sprite`
      const destination = join(libraryDirectory, filename)
      await writeSprite(destination, sprite, force)
      await updateLibraryIndex()
      printSummary(sprite, destination)
      console.log('Personagem disponível na biblioteca do editor com as animações padrão.')
      return
    }

    case 'export': {
      const input = requiredPositional(positionals, 0, 'o personagem (nome ou arquivo .sprite)')
      if (options.animation === true || options.output === true) throw new Error('--animation e --output precisam de um valor.')
      const path = resolveSpritePath(input)
      const sprite = await readSprite(path)
      const wanted = optionString(options, 'animation')
      const names = wanted ? wanted.split(',').map((name) => name.trim()).filter(Boolean) : []
      await exportAnimations(sprite, names, safeFileName(basename(path, extname(path))), outputPath(options, 'export'), force)
      return
    }

    case 'apply': {
      const sourcePath = requiredPositional(positionals, 0, 'o .sprite de origem')
      const targetPath = requiredPositional(positionals, 1, 'o .sprite de destino')
      const source = await readSprite(sourcePath)
      const target = await readSprite(targetPath)
      const result = applySpriteAnimations(source, target, animationNames(options))
      const targetBase = basename(targetPath, extname(targetPath))
      const destination = outputPath(options, `${targetBase}-animado.sprite`)
      await writeSprite(destination, result, force)
      printSummary(result, destination)
      return
    }

    case 'bind': {
      const sourcePath = requiredPositional(positionals, 0, 'o arquivo .sprite')
      const assignments = optionString(options, 'bindings')
      if (!assignments) throw new Error('Use --bindings slot=id-do-asset,outro-slot=outro-id.')
      const sprite = await readSprite(sourcePath)
      for (const assignment of assignments.split(',')) {
        const [slot, assetId] = assignment.split('=').map((value) => value.trim())
        if (!SPRITE_SLOTS.includes(slot as SpriteSlot)) throw new Error(`Slot desconhecido: ${slot}`)
        if (!sprite.character.assets.some((asset) => asset.id === assetId)) throw new Error(`Asset não encontrado: ${assetId}`)
        sprite.bindings[slot as SpriteSlot] = assetId
      }
      sprite.character.spriteBindings = { ...sprite.bindings }
      const sourceBase = basename(sourcePath, extname(sourcePath))
      const destination = outputPath(options, `${sourceBase}-vinculado.sprite`)
      await writeSprite(destination, sprite, force)
      console.log(`Vínculos atualizados: ${destination}`)
      return
    }

    case 'unpack': {
      const sourcePath = requiredPositional(positionals, 0, 'o arquivo .sprite')
      const sprite = await readSprite(sourcePath)
      const destination = outputPath(options, `${slugifySpriteName(sprite.name)}.json`)
      if (!force && existsSync(destination)) throw new Error(`O arquivo ${destination} já existe. Use --force para substituí-lo.`)
      await mkdir(dirname(destination), { recursive: true })
      const project: Project = { version: 1, characters: [sprite.character] }
      await writeFile(destination, `${JSON.stringify(project, null, 2)}\n`, 'utf8')
      console.log(`Projeto criado: ${destination}`)
      return
    }

    case 'fundos': {
      const videos = existsSync(backgroundsDirectory)
        ? (await readdir(backgroundsDirectory)).filter((file) => /\.(mp4|webm|mov|m4v)$/i.test(file)).sort()
        : []
      if (!videos.length) {
        console.log('Nenhum vídeo na pasta fundos/. Copie arquivos .mp4 para lá.')
        return
      }
      for (const video of videos) console.log(`  ${video.replace(/\.[^.]+$/, '')}  (${video})`)
      return
    }

    case 'reindex': {
      const sprites = await updateLibraryIndex()
      console.log(`Biblioteca atualizada: ${sprites.length} personagem(ns).`)
      return
    }

    case 'seed': {
      const character = makeDefaultProject().characters[0]
      const portable = await embedCharacter(character, projectRoot)
      const sprite = createSpriteFile(portable)
      const destination = join(libraryDirectory, 'cartunesco.sprite')
      await writeSprite(destination, sprite, force)
      await updateLibraryIndex()
      console.log('Personagem de exemplo instalado em personagens/cartunesco.sprite.')
      return
    }

    default:
      throw new Error(`Comando desconhecido: ${command}. Use "pnpm sprite help".`)
  }
}

main().catch((error: unknown) => {
  console.error(`\nErro: ${error instanceof Error ? error.message : String(error)}`)
  process.exitCode = 1
})
