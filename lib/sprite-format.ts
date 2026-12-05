import { MAX_ASSET_IMAGES } from '../components/spriteforge/utils'
import type { Animation, Character, Frame, SpriteBindings, SpriteSlot, Transform } from '@/components/spriteforge/types'

export type { SpriteBindings, SpriteSlot } from '@/components/spriteforge/types'

export const SPRITE_FORMAT = 'spriteforge.sprite' as const
export const SPRITE_VERSION = 1 as const

export const SPRITE_SLOTS = [
  'root',
  'torso',
  'head',
  'upperArmRight',
  'lowerArmRight',
  'handRight',
  'upperArmLeft',
  'lowerArmLeft',
  'handLeft',
  'upperLegRight',
  'lowerLegRight',
  'footRight',
  'upperLegLeft',
  'lowerLegLeft',
  'footLeft',
] as const

export type SpriteFile = {
  format: typeof SPRITE_FORMAT
  version: typeof SPRITE_VERSION
  name: string
  character: Character
  bindings: SpriteBindings
}

export type SpriteLibraryEntry = {
  file: string
  name: string
  characterId: string
  assetCount: number
  bindings: SpriteSlot[]
  animations: Array<{ name: string; fps: number; loop: boolean; frames: number }>
}

export type SpriteLibraryIndex = {
  version: 1
  sprites: SpriteLibraryEntry[]
}

const SLOT_ALIASES: Record<SpriteSlot, string[]> = {
  root: ['root', 'raiz', 'pelvis', 'quadril', 'hips'],
  torso: ['tronco', 'torso', 'corpo', 'body', 'chest'],
  head: ['cabeca', 'head'],
  upperArmRight: ['bracosupd', 'bracosuperiord', 'bracosuperiordireito', 'upperarmright', 'rightupperarm', 'upperarmr'],
  lowerArmRight: ['antebracod', 'antebracodireito', 'lowerarmright', 'rightlowerarm', 'forearmright', 'forearmr'],
  handRight: ['maod', 'maodireita', 'handright', 'righthand', 'handr'],
  upperArmLeft: ['bracosupe', 'bracosuperiore', 'bracosuperioresquerdo', 'upperarmleft', 'leftupperarm', 'upperarml'],
  lowerArmLeft: ['antebracoe', 'antebracoesquerdo', 'lowerarmleft', 'leftlowerarm', 'forearmleft', 'forearml'],
  handLeft: ['maoe', 'maoesquerda', 'handleft', 'lefthand', 'handl'],
  upperLegRight: ['coxad', 'coxadireita', 'upperlegright', 'rightupperleg', 'thighright', 'thighr'],
  lowerLegRight: ['canelad', 'caneladireita', 'lowerlegright', 'rightlowerleg', 'shind', 'shinright'],
  footRight: ['sapatod', 'sapatodireito', 'ped', 'pedireito', 'footright', 'rightfoot', 'footr'],
  upperLegLeft: ['coxae', 'coxaesquerda', 'upperlegleft', 'leftupperleg', 'thighleft', 'thighl'],
  lowerLegLeft: ['canelae', 'canelaesquerda', 'lowerlegleft', 'leftlowerleg', 'shine', 'shinleft'],
  footLeft: ['sapatoe', 'sapatoesquerdo', 'pee', 'peesquerdo', 'footleft', 'leftfoot', 'footl'],
}

const FALLBACK_TRANSFORM: Transform = {
  x: 0,
  y: 0,
  scaleX: 1,
  scaleY: 1,
  rotation: 0,
  opacity: 1,
  visible: true,
  flipX: false,
}

let generatedId = 0

function nextId(prefix: string): string {
  generatedId += 1
  return `${prefix}_${Date.now().toString(36)}_${generatedId.toString(36)}_${Math.random().toString(36).slice(2, 7)}`
}

function normalizeKey(value: string): string {
  return value
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .replace(/[^a-z0-9]/g, '')
}

export function slugifySpriteName(value: string): string {
  return normalizeKey(value).slice(0, 64) || 'personagem'
}

export function inferSpriteBindings(character: Character): SpriteBindings {
  const bindings: SpriteBindings = {}
  const usedAssets = new Set<string>()
  const candidates = character.assets.map((asset) => ({
    id: asset.id,
    keys: [normalizeKey(asset.id), normalizeKey(asset.name)],
  }))

  for (const exact of [true, false]) {
    for (const slot of SPRITE_SLOTS) {
      if (bindings[slot]) continue
      const match = candidates.find((candidate) => {
        if (usedAssets.has(candidate.id)) return false
        return SLOT_ALIASES[slot].some((alias) =>
          candidate.keys.some((key) => (exact ? key === alias : alias.length >= 5 && key.includes(alias))),
        )
      })
      if (match) {
        bindings[slot] = match.id
        usedAssets.add(match.id)
      }
    }
  }

  return bindings
}

export function createSpriteFile(character: Character, bindings?: SpriteBindings): SpriteFile {
  const resolvedBindings = bindings ?? { ...inferSpriteBindings(character), ...character.spriteBindings }
  return {
    format: SPRITE_FORMAT,
    version: SPRITE_VERSION,
    name: character.name,
    character: {
      ...(JSON.parse(JSON.stringify(character)) as Character),
      spriteBindings: { ...resolvedBindings },
      ...(character.basePose || character.animations[0]?.frames[0]
        ? { basePose: JSON.parse(JSON.stringify(baseFrame(character))) as Frame }
        : {}),
    },
    bindings: { ...resolvedBindings },
  }
}

export function serializeSpriteFile(sprite: SpriteFile): string {
  return `${JSON.stringify(sprite, null, 2)}\n`
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

export function validateSpriteFile(value: unknown): string[] {
  if (!isRecord(value)) return ['O conteúdo precisa ser um objeto JSON.']
  const sprite = value as unknown as SpriteFile
  const errors: string[] = []

  if (sprite.format !== SPRITE_FORMAT) errors.push(`format precisa ser "${SPRITE_FORMAT}".`)
  if (sprite.version !== SPRITE_VERSION) errors.push(`version precisa ser ${SPRITE_VERSION}.`)
  if (typeof sprite.name !== 'string' || !sprite.name.trim()) errors.push('name precisa ser um texto não vazio.')
  if (!isRecord(sprite.character)) return [...errors, 'character precisa ser um objeto.']

  const character = sprite.character
  if (typeof character.id !== 'string' || !character.id) errors.push('character.id é obrigatório.')
  if (!Number.isFinite(character.canvasWidth) || character.canvasWidth <= 0) errors.push('canvasWidth precisa ser positivo.')
  if (!Number.isFinite(character.canvasHeight) || character.canvasHeight <= 0) errors.push('canvasHeight precisa ser positivo.')
  if (!Array.isArray(character.assets) || character.assets.length === 0) errors.push('O personagem precisa ter ao menos um asset.')
  if (!Array.isArray(character.animations) || character.animations.length === 0) errors.push('O personagem precisa ter ao menos uma animação.')
  if (errors.length) return errors

  const assetIds = new Set<string>()
  for (const asset of character.assets) {
    if (!asset || typeof asset.id !== 'string' || !asset.id) {
      errors.push('Todo asset precisa de um id.')
      continue
    }
    if (assetIds.has(asset.id)) errors.push(`Asset duplicado: ${asset.id}.`)
    assetIds.add(asset.id)
    if (typeof asset.name !== 'string' || !asset.name) errors.push(`Asset ${asset.id} não tem nome.`)
    if (typeof asset.src !== 'string' || !asset.src) errors.push(`Asset ${asset.id} não tem imagem.`)
    if (!Number.isFinite(asset.width) || asset.width <= 0 || !Number.isFinite(asset.height) || asset.height <= 0) {
      errors.push(`Asset ${asset.id} tem dimensões inválidas.`)
    }
    if (asset.variants !== undefined) {
      if (!Array.isArray(asset.variants) || asset.variants.length >= MAX_ASSET_IMAGES) {
        errors.push(`Asset ${asset.id} tem variações inválidas (máximo de ${MAX_ASSET_IMAGES} imagens no total).`)
      } else {
        asset.variants.forEach((variant, index) => {
          const valid =
            variant && typeof variant.src === 'string' && variant.src &&
            Number.isFinite(variant.width) && variant.width > 0 &&
            Number.isFinite(variant.height) && variant.height > 0
          if (!valid) errors.push(`Variação ${index + 1} do asset ${asset.id} é inválida.`)
        })
      }
    }
  }

  for (const [slot, assetId] of Object.entries(sprite.bindings ?? {})) {
    if (!SPRITE_SLOTS.includes(slot as SpriteSlot)) errors.push(`Vínculo desconhecido: ${slot}.`)
    if (typeof assetId !== 'string' || !assetIds.has(assetId)) errors.push(`Vínculo ${slot} aponta para um asset inexistente.`)
  }

  for (const [childId, link] of Object.entries(character.rig ?? {})) {
    if (!assetIds.has(childId)) errors.push(`Articulação de asset inexistente: ${childId}.`)
    if (!link || !assetIds.has(link.parentId)) errors.push(`Articulação ${childId} tem pai inexistente.`)
    if (link?.parentId === childId) errors.push(`Articulação ${childId} aponta para si mesma.`)
  }

  if (character.basePose !== undefined) {
    const pose = character.basePose
    if (!isRecord(pose) || !isRecord(pose.transforms)) {
      errors.push('basePose inválida.')
    } else {
      for (const [assetId, transform] of Object.entries(pose.transforms)) {
        if (!assetIds.has(assetId)) errors.push(`basePose referencia asset inexistente: ${assetId}.`)
        if (!isRecord(transform) || !(['x', 'y', 'scaleX', 'scaleY', 'rotation', 'opacity'] as const).every((field) => Number.isFinite(transform[field]))) {
          errors.push(`basePose tem transform inválido em ${assetId}.`)
        }
      }
    }
  }

  const animationIds = new Set<string>()
  for (const animation of character.animations) {
    if (!animation || typeof animation.id !== 'string' || !animation.id) {
      errors.push('Toda animação precisa de um id.')
      continue
    }
    if (animationIds.has(animation.id)) errors.push(`Animação duplicada: ${animation.id}.`)
    animationIds.add(animation.id)
    if (typeof animation.name !== 'string' || !animation.name) errors.push(`Animação ${animation.id} não tem nome.`)
    if (!Number.isFinite(animation.fps) || animation.fps <= 0) errors.push(`FPS inválido em ${animation.name}.`)
    if (!Array.isArray(animation.frames) || animation.frames.length === 0) {
      errors.push(`Animação ${animation.name} não tem frames.`)
      continue
    }
    for (const frame of animation.frames) {
      if (!frame || !isRecord(frame.transforms)) {
        errors.push(`Frame inválido em ${animation.name}.`)
        continue
      }
      for (const [assetId, transform] of Object.entries(frame.transforms)) {
        if (!assetIds.has(assetId)) errors.push(`Frame ${frame.id} referencia asset inexistente: ${assetId}.`)
        if (!isRecord(transform)) {
          errors.push(`Transform inválido para ${assetId} em ${animation.name}.`)
          continue
        }
        for (const field of ['x', 'y', 'scaleX', 'scaleY', 'rotation', 'opacity'] as const) {
          if (!Number.isFinite(transform[field])) errors.push(`Campo ${field} inválido em ${assetId}/${animation.name}.`)
        }
      }
    }
  }

  return errors
}

export function parseSpriteFile(text: string): SpriteFile {
  let data: unknown
  try {
    data = JSON.parse(text)
  } catch {
    throw new Error('O arquivo .sprite não contém JSON válido.')
  }
  const errors = validateSpriteFile(data)
  if (errors.length) throw new Error(`Arquivo .sprite inválido:\n${errors.map((error) => `- ${error}`).join('\n')}`)
  return data as SpriteFile
}

function baseFrame(character: Character): Frame {
  // Arquivos antigos não têm basePose: usa o primeiro frame, e ele é fixado ao salvar.
  const frame = character.basePose ?? character.animations[0]?.frames[0]
  if (!frame) throw new Error(`O personagem ${character.name} não possui uma pose base.`)
  return frame
}

function ratio(value: number, base: number): number {
  return Math.abs(base) > 0.0001 ? value / base : 1
}

function selectedAnimations(source: SpriteFile, names?: string[]): Animation[] {
  if (!names?.length) return source.character.animations
  const requested = new Set(names)
  const animations = source.character.animations.filter((animation) => requested.has(animation.name))
  const missing = names.filter((name) => !animations.some((animation) => animation.name === name))
  if (missing.length) throw new Error(`Animações não encontradas em ${source.name}: ${missing.join(', ')}.`)
  return animations
}

/** Aplica deltas da pose de origem à pose base do destino, preservando escala e encaixes do novo rig. */
export function retargetSpriteAnimations(source: SpriteFile, target: SpriteFile, names?: string[]): Animation[] {
  const sharedSlots = SPRITE_SLOTS.filter((slot) => source.bindings[slot] && target.bindings[slot])
  if (!sharedSlots.length) {
    throw new Error('Os personagens não compartilham vínculos. Nomeie as peças ou ajuste bindings no .sprite.')
  }

  const sourceBase = baseFrame(source.character)
  const targetBase = baseFrame(target.character)
  const animations = selectedAnimations(source, names)

  return animations.map((animation) => ({
    ...animation,
    id: nextId('anim'),
    frames: animation.frames.map((frame) => {
      const transforms: Record<string, Transform> = Object.fromEntries(
        target.character.assets.map((asset) => [
          asset.id,
          { ...(targetBase.transforms[asset.id] ?? FALLBACK_TRANSFORM) },
        ]),
      )

      for (const slot of sharedSlots) {
        const sourceAssetId = source.bindings[slot]
        const targetAssetId = target.bindings[slot]
        if (!sourceAssetId || !targetAssetId) continue
        const current = frame.transforms[sourceAssetId]
        if (!current) continue
        const sourceRest = sourceBase.transforms[sourceAssetId] ?? FALLBACK_TRANSFORM
        const targetRest = targetBase.transforms[targetAssetId] ?? FALLBACK_TRANSFORM

        transforms[targetAssetId] = {
          ...targetRest,
          x: targetRest.x + current.x - sourceRest.x,
          y: targetRest.y + current.y - sourceRest.y,
          rotation: targetRest.rotation + current.rotation - sourceRest.rotation,
          scaleX: targetRest.scaleX * ratio(current.scaleX, sourceRest.scaleX),
          scaleY: targetRest.scaleY * ratio(current.scaleY, sourceRest.scaleY),
          opacity: Math.min(1, Math.max(0, targetRest.opacity * ratio(current.opacity, sourceRest.opacity))),
          visible: targetRest.visible && current.visible,
          flipX: current.flipX === sourceRest.flipX ? targetRest.flipX : !targetRest.flipX,
        }
      }

      return { id: nextId('frame'), transforms }
    }),
  }))
}

export function applySpriteAnimations(source: SpriteFile, target: SpriteFile, names?: string[]): SpriteFile {
  const pending = new Map(retargetSpriteAnimations(source, target, names).map((animation) => [animation.name, animation]))
  const replacedNames = new Set(pending.keys())
  // Substitui cada animação na mesma posição; as novas entram no final.
  const animations = target.character.animations.flatMap((current) => {
    if (!replacedNames.has(current.name)) return [current]
    const replacement = pending.get(current.name)
    pending.delete(current.name)
    return replacement ? [replacement] : []
  })
  return {
    ...target,
    character: {
      ...target.character,
      spriteBindings: { ...target.bindings },
      basePose: baseFrame(target.character),
      animations: [...animations, ...pending.values()],
    },
  }
}

export function makeSpriteLibraryEntry(sprite: SpriteFile, file: string): SpriteLibraryEntry {
  return {
    file,
    name: sprite.name,
    characterId: sprite.character.id,
    assetCount: sprite.character.assets.length,
    bindings: SPRITE_SLOTS.filter((slot) => Boolean(sprite.bindings[slot])),
    animations: sprite.character.animations.map((animation) => ({
      name: animation.name,
      fps: animation.fps,
      loop: animation.loop,
      frames: animation.frames.length,
    })),
  }
}
