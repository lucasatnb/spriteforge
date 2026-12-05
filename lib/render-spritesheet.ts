import { getWorldTransforms } from '../components/spriteforge/rig'
import { getAssetImage } from '../components/spriteforge/utils'
import type { Animation, Character } from '../components/spriteforge/types'

export type SheetLayout = {
  columns: number
  rows: number
  width: number
  height: number
  frames: Array<{ index: number; x: number; y: number; width: number; height: number }>
}

export function getSheetLayout(character: Character, animation: Animation): SheetLayout {
  const count = animation.frames.length
  const columns = Math.ceil(Math.sqrt(count))
  const rows = Math.ceil(count / columns)
  const width = character.canvasWidth
  const height = character.canvasHeight
  return {
    columns,
    rows,
    width: columns * width,
    height: rows * height,
    frames: animation.frames.map((_, index) => ({
      index,
      x: (index % columns) * width,
      y: Math.floor(index / columns) * height,
      width,
      height,
    })),
  }
}

/** Só as operações de canvas usadas aqui; vale para o navegador e para o Node. */
type SheetContext<Image> = {
  globalAlpha: number
  save(): void
  restore(): void
  beginPath(): void
  rect(x: number, y: number, width: number, height: number): void
  clip(): void
  translate(x: number, y: number): void
  rotate(angle: number): void
  scale(x: number, y: number): void
  drawImage(image: Image, x: number, y: number, width: number, height: number): void
}

/** Desenho usado pelo editor e pela CLI. images[assetIndex][variante]: 0 = imagem principal, n = asset.variants[n - 1]. */
export function drawSpritesheet<Image>(
  context: SheetContext<Image>,
  character: Character,
  animation: Animation,
  images: Image[][],
): void {
  getSheetLayout(character, animation).frames.forEach((cell) => {
    const world = getWorldTransforms(character, animation.frames[cell.index])
    context.save()
    // Impede que uma peça fora do canvas invada o frame vizinho.
    context.beginPath()
    context.rect(cell.x, cell.y, cell.width, cell.height)
    context.clip()
    character.assets.forEach((asset, assetIndex) => {
      const transform = world[asset.id]
      if (!transform || !transform.visible) return
      context.save()
      context.globalAlpha = transform.opacity
      context.translate(cell.x + transform.x, cell.y + transform.y)
      context.rotate((transform.rotation * Math.PI) / 180)
      context.scale(transform.flipX ? -transform.scaleX : transform.scaleX, transform.scaleY)
      const variant = transform.variant && images[assetIndex][transform.variant] ? transform.variant : 0
      const { width, height } = getAssetImage(asset, variant)
      context.drawImage(images[assetIndex][variant], -width / 2, -height / 2, width, height)
      context.restore()
    })
    context.restore()
  })
}
