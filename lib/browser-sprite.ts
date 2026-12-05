import type { Character } from '@/components/spriteforge/types'
import { downloadFile, normalizeProject } from '@/components/spriteforge/utils'
import {
  createSpriteFile,
  parseSpriteFile,
  serializeSpriteFile,
  slugifySpriteName,
  type SpriteFile,
} from '@/lib/sprite-format'

function blobToDataUrl(blob: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(reader.result as string)
    reader.onerror = () => reject(reader.error)
    reader.readAsDataURL(blob)
  })
}

async function embedSource(src: string): Promise<string> {
  if (src.startsWith('data:')) return src
  const response = await fetch(src)
  if (!response.ok) throw new Error(`Não foi possível carregar ${src}.`)
  return blobToDataUrl(await response.blob())
}

export async function makePortableSprite(character: Character): Promise<SpriteFile> {
  const assets = await Promise.all(
    character.assets.map(async (asset) => ({
      ...asset,
      src: await embedSource(asset.src),
      ...(asset.variants?.length
        ? { variants: await Promise.all(asset.variants.map(async (variant) => ({ ...variant, src: await embedSource(variant.src) }))) }
        : {}),
    })),
  )
  const background = {
    ...character.background,
    imageSrc: character.background.imageSrc ? await embedSource(character.background.imageSrc) : null,
  }
  return createSpriteFile({ ...character, assets, background })
}

export async function downloadCharacterSprite(character: Character): Promise<SpriteFile> {
  const sprite = await makePortableSprite(character)
  downloadFile(
    `${slugifySpriteName(character.name)}.sprite`,
    new Blob([serializeSpriteFile(sprite)], { type: 'application/json' }),
  )
  return sprite
}

export async function readSpriteFile(file: File): Promise<SpriteFile> {
  return parseSpriteFile(await file.text())
}

export async function readSpriteUrl(url: string): Promise<SpriteFile> {
  const response = await fetch(url)
  if (!response.ok) throw new Error(`Não foi possível abrir ${url}.`)
  return parseSpriteFile(await response.text())
}

export function normalizeSpriteCharacter(sprite: SpriteFile): Character {
  const character = normalizeProject({ version: 1, characters: [sprite.character] }).characters[0]
  return { ...character, spriteBindings: { ...sprite.bindings } }
}
