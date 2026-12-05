import type { Character, Frame } from './types'
import { getWorldTransforms } from './rig'
import { getAssetImage } from './utils'

type FramePreviewProps = {
  character: Character
  frame: Frame
  size: number
}

export function FramePreview({ character, frame, size }: FramePreviewProps) {
  const zoom = size / Math.max(character.canvasWidth, character.canvasHeight)
  const width = character.canvasWidth * zoom
  const height = character.canvasHeight * zoom
  const world = getWorldTransforms(character, frame)

  return (
    <div
      className="relative overflow-hidden rounded-[2px]"
      style={{
        width,
        height,
        backgroundImage:
          'linear-gradient(45deg, #d4d4d8 25%, transparent 25%), linear-gradient(-45deg, #d4d4d8 25%, transparent 25%), linear-gradient(45deg, transparent 75%, #d4d4d8 75%), linear-gradient(-45deg, transparent 75%, #d4d4d8 75%)',
        backgroundSize: '8px 8px',
        backgroundPosition: '0 0, 0 4px, 4px -4px, -4px 0',
        backgroundColor: '#fafafa',
      }}
    >
      {character.assets.map((asset, index) => {
        const transform = world[asset.id]
        if (!transform || !transform.visible) return null
        const image = getAssetImage(asset, transform.variant)
        return (
          <img
            key={asset.id}
            src={image.src}
            alt=""
            draggable={false}
            style={{
              position: 'absolute',
              left: transform.x * zoom,
              top: transform.y * zoom,
              width: image.width * zoom,
              height: image.height * zoom,
              transform: `translate(-50%, -50%) rotate(${transform.rotation}deg) scale(${transform.flipX ? -transform.scaleX : transform.scaleX}, ${transform.scaleY})`,
              opacity: transform.opacity,
              zIndex: index + 1,
            }}
          />
        )
      })}
    </div>
  )
}
