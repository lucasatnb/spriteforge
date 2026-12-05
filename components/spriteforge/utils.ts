import { attachAsset } from './rig'
import type { Asset, Character, Frame, Project, Transform } from './types'

export const DEFAULT_SCALE = 0.1

/**
 * Máximo de imagens por peça: a principal + variações (ex.: 10 bocas, ou um monte de braços).
 * As teclas 1–9 e 0 escolhem as dez primeiras; as demais se escolhem pela miniatura ou pelo seletor.
 */
export const MAX_ASSET_IMAGES = 60

export type AssetImage = { src: string; width: number; height: number }

/** Imagem do asset para um frame. variant 0 (ou inválido) = imagem principal. */
export function getAssetImage(asset: Asset, variant = 0): AssetImage {
  const extra = variant > 0 ? asset.variants?.[variant - 1] : undefined
  return extra ?? { src: asset.src, width: asset.width, height: asset.height }
}

/** Todas as imagens do asset, na ordem: principal, variante 1, variante 2... */
export function getAssetImages(asset: Asset): AssetImage[] {
  return [getAssetImage(asset), ...(asset.variants ?? [])]
}

let counter = 0
export function uid(prefix = 'id'): string {
  counter += 1
  const rand = Math.random().toString(36).slice(2, 8)
  return `${prefix}_${Date.now().toString(36)}${counter.toString(36)}${rand}`
}

export function clamp(value: number, min: number, max: number): number {
  return Math.min(max, Math.max(min, value))
}

export function defaultTransform(scale = DEFAULT_SCALE): Transform {
  return {
    x: 0,
    y: 0,
    scaleX: scale,
    scaleY: scale,
    rotation: 0,
    opacity: 1,
    visible: true,
    flipX: false,
  }
}

export function createFrame(assets: Asset[], scale = DEFAULT_SCALE): Frame {
  const transforms: Record<string, Transform> = {}
  for (const asset of assets) transforms[asset.id] = defaultTransform(scale)
  return { id: uid('frame'), transforms }
}

export function cloneFrame(frame: Frame): Frame {
  const transforms: Record<string, Transform> = {}
  for (const [assetId, transform] of Object.entries(frame.transforms)) {
    transforms[assetId] = { ...transform }
  }
  return { id: uid('frame'), transforms }
}

export function cloneCharacter(character: Character): Character {
  const idMap = new Map<string, string>()
  const assets = character.assets.map((asset) => {
    const newId = uid('asset')
    idMap.set(asset.id, newId)
    return { ...asset, id: newId }
  })
  const animations = character.animations.map((animation) => ({
    ...animation,
    id: uid('anim'),
    frames: animation.frames.map((frame) => {
      const transforms: Record<string, Transform> = {}
      for (const [oldId, transform] of Object.entries(frame.transforms)) {
        const newId = idMap.get(oldId)
        if (newId) transforms[newId] = { ...transform }
      }
      return { id: uid('frame'), transforms }
    }),
  }))
  const rig: NonNullable<Character['rig']> = {}
  Object.entries(character.rig ?? {}).forEach(([oldId, link]) => {
    const newId = idMap.get(oldId)
    const parentId = idMap.get(link.parentId)
    if (!newId || !parentId) return
    rig[newId] = {
      parentId,
      parentAnchor: { ...link.parentAnchor },
      childAnchor: { ...link.childAnchor },
    }
  })
  const spriteBindings = Object.fromEntries(
    Object.entries(character.spriteBindings ?? {}).flatMap(([slot, oldId]) => {
      const newId = oldId ? idMap.get(oldId) : undefined
      return newId ? [[slot, newId]] : []
    }),
  ) as Character['spriteBindings']
  const basePose = character.basePose && {
    id: uid('frame'),
    transforms: Object.fromEntries(
      Object.entries(character.basePose.transforms).flatMap(([oldId, transform]) => {
        const newId = idMap.get(oldId)
        return newId ? [[newId, { ...transform }]] : []
      }),
    ),
  }
  return { ...character, id: uid('char'), name: `${character.name} (cópia)`, assets, rig, spriteBindings, basePose, animations }
}

function assetSrc(name: string): string {
  const overrides = (
    globalThis as { __SPRITEFORGE_ASSETS__?: Record<string, string> }
  ).__SPRITEFORGE_ASSETS__
  return overrides?.[name] ?? `/assets/${name}.png`
}

function partSrc(name: string): string {
  const overrides = (
    globalThis as { __SPRITEFORGE_ASSETS__?: Record<string, string> }
  ).__SPRITEFORGE_ASSETS__
  return overrides?.[name] ?? `/assets/parts/${name}.png`
}

const PARTS = [
  ['braco_sup_d', 'Braço superior D', 82, 154, 468, 320],
  ['antebraco_d', 'Antebraço D', 60, 138, 478, 428],
  ['mao_d', 'Mão D', 72, 132, 482, 538],
  ['coxa_d', 'Coxa D', 87, 186, 395, 550],
  ['canela_d', 'Canela D', 72, 190, 395, 713],
  ['sapato_d', 'Sapato D', 95, 96, 395, 848],
  ['coxa_e', 'Coxa E', 88, 186, 305, 550],
  ['canela_e', 'Canela E', 73, 190, 305, 713],
  ['sapato_e', 'Sapato E', 96, 96, 305, 848],
  ['tronco', 'Tronco', 242, 246, 350, 358],
  ['cabeca', 'Cabeça', 176, 220, 350, 150],
  ['braco_sup_e', 'Braço superior E', 83, 154, 232, 320],
  ['antebraco_e', 'Antebraço E', 61, 138, 222, 428],
  ['mao_e', 'Mão E', 73, 132, 218, 538],
] as const

const PARENTS: Record<string, string> = {
  cabeca: 'tronco',
  braco_sup_d: 'tronco',
  braco_sup_e: 'tronco',
  antebraco_d: 'braco_sup_d',
  antebraco_e: 'braco_sup_e',
  mao_d: 'antebraco_d',
  mao_e: 'antebraco_e',
  coxa_d: 'tronco',
  coxa_e: 'tronco',
  canela_d: 'coxa_d',
  canela_e: 'coxa_e',
  sapato_d: 'canela_d',
  sapato_e: 'canela_e',
}

export function makeDefaultProject(): Project {
  const assets: Asset[] = PARTS.map(([id, name, width, height]) => ({
    id,
    name,
    src: partSrc(id),
    width,
    height,
  }))
  const baseFrame: Frame = {
    id: 'frame_base',
    transforms: Object.fromEntries(
      PARTS.map(([id, , , , x, y]) => [id, { ...defaultTransform(1), x, y }]),
    ),
  }
  let character: Character = {
    id: 'char_cartunesco',
    name: 'Personagem Cartunesco',
    canvasWidth: 700,
    canvasHeight: 1000,
    background: { mode: 'solid', color: '#171a20', imageSrc: null, showInExport: false },
    assets,
    rig: {},
    animations: [{ id: 'anim_idle', name: 'Idle', fps: 8, loop: true, frames: [baseFrame] }],
  }

  Object.entries(PARENTS).forEach(([childId, parentId]) => {
    character = attachAsset(
      character,
      childId,
      parentId,
      character.animations[0].frames[0],
    )
  })

  const assembledFrame = character.animations[0].frames[0]
  const idleFrames = Array.from({ length: 8 }, (_, index) => {
    const frame = cloneFrame(assembledFrame)
    const phase = (Math.PI * 2 * index) / 8
    const bob = Math.sin(phase) * 4
    frame.transforms.tronco.y += bob
    frame.transforms.cabeca.rotation += Math.sin(phase) * 2
    frame.transforms.braco_sup_e.rotation += Math.sin(phase) * 3
    frame.transforms.braco_sup_d.rotation -= Math.sin(phase) * 3
    return frame
  })
  const walkFrames = Array.from({ length: 8 }, (_, index) => {
    const frame = cloneFrame(assembledFrame)
    const phase = (Math.PI * 2 * index) / 8
    const bob = Math.cos(phase * 2) * 5
    const swing = Math.sin(phase)
    frame.transforms.tronco.y += bob
    frame.transforms.cabeca.rotation += Math.sin(phase) * 2
    frame.transforms.braco_sup_e.rotation -= swing * 20
    frame.transforms.braco_sup_d.rotation += swing * 20
    frame.transforms.antebraco_e.rotation -= swing * 10
    frame.transforms.antebraco_d.rotation += swing * 10
    frame.transforms.coxa_e.rotation += swing * 25
    frame.transforms.coxa_d.rotation -= swing * 25
    frame.transforms.canela_e.rotation += Math.sin(phase - 0.6) * 16
    frame.transforms.canela_d.rotation -= Math.sin(phase - 0.6) * 16
    return frame
  })

  character.basePose = cloneFrame(assembledFrame)
  character.animations = [
    { id: 'anim_idle', name: 'Idle', fps: 8, loop: true, frames: idleFrames },
    { id: 'anim_walk', name: 'Caminhada', fps: 8, loop: true, frames: walkFrames },
  ]
  return { version: 1, characters: [character] }
}

/** Preenche campos de projetos antigos e do JSON de demonstração do ZIP. */
export function normalizeProject(input: Project): Project {
  return {
    version: 1,
    characters: input.characters.map((source) => {
      const character = source as Character & { background?: Character['background'] }
      const assets = character.assets.map((asset) => ({
        ...asset,
        width: asset.width || 32,
        height: asset.height || 32,
      }))
      const normalizeFrame = (frame: Frame): Frame => ({
        ...frame,
        id: frame.id ?? uid('frame'),
        transforms: Object.fromEntries(
          assets.map((asset) => {
            const oldAsset = asset as Asset & { x?: number; y?: number }
            const old = (frame.transforms?.[asset.id] ?? {}) as Partial<Transform>
            return [
              asset.id,
              {
                ...defaultTransform(1),
                x: oldAsset.x ?? character.canvasWidth / 2,
                y: oldAsset.y ?? character.canvasHeight / 2,
                ...old,
                scaleX: old.scaleX ?? 1,
                scaleY: old.scaleY ?? 1,
                visible: old.visible ?? true,
                flipX: old.flipX ?? false,
                opacity: old.opacity ?? 1,
              },
            ]
          }),
        ),
      })
      const animations = character.animations.map((animation) => ({
        ...animation,
        frames: animation.frames.map(normalizeFrame),
      }))
      const basePose = character.basePose ? normalizeFrame(character.basePose) : undefined
      return {
        ...character,
        background: {
          mode: character.background?.mode ?? 'checker',
          color: character.background?.color ?? '#171a20',
          imageSrc: character.background?.imageSrc ?? null,
          showInExport: character.background?.showInExport ?? false,
          videoName: character.background?.videoName ?? null,
        },
        assets,
        rig: character.rig ?? {},
        basePose,
        animations,
      }
    }),
  }
}

export function downloadFile(filename: string, blob: Blob): void {
  const url = URL.createObjectURL(blob)
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = filename
  anchor.click()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}

export function loadImage(src: string): Promise<HTMLImageElement> {
  return new Promise((resolve, reject) => {
    const image = new Image()
    image.crossOrigin = 'anonymous'
    image.onload = () => resolve(image)
    image.onerror = reject
    image.src = src
  })
}

// Mantido para projetos standalone que usam os quatro sprites originais.
export function legacyAssetSrc(name: 'hero' | 'cape' | 'shadow' | 'background'): string {
  return assetSrc(name)
}
