'use client'

import { useRef, useState } from 'react'
import type { Character, Frame, Point, Transform, WorkspaceMode } from './types'
import {
  getJointPosition,
  getWorldTransforms,
  rawTransform,
  wouldCreateCycle,
} from './rig'
import { clamp, getAssetImage } from './utils'
import { urlDoFundo } from '@/lib/pastas-cliente'

type DragMode = 'move' | 'scale' | 'rotate'

function normalizeDegrees(value: number): number {
  return ((value + 180) % 360 + 360) % 360 - 180
}

type SpriteCanvasProps = {
  character: Character
  frame: Frame
  zoom: number
  playing: boolean
  selectedAssetId: string | null
  onSelectAsset: (id: string | null) => void
  onUpdateTransform: (assetId: string, patch: Partial<Transform>) => void
  mode?: WorkspaceMode
  showJoints?: boolean
  snapEnabled?: boolean
  onAttachAsset?: (childId: string, parentId: string) => void
  onUpdateJoint?: (childId: string, point: Point) => void
  onDropAsset?: (assetId: string, point: Point) => void
}

export function SpriteCanvas({
  character,
  frame,
  zoom,
  playing,
  selectedAssetId,
  onSelectAsset,
  onUpdateTransform,
  mode = 'animation',
  showJoints = false,
  snapEnabled = true,
  onAttachAsset,
  onUpdateJoint,
  onDropAsset,
}: SpriteCanvasProps) {
  const canvasRef = useRef<HTMLDivElement>(null)
  const [snapTargetId, setSnapTargetId] = useState<string | null>(null)
  const world = getWorldTransforms(character, frame)
  const cw = character.canvasWidth * zoom
  const ch = character.canvasHeight * zoom
  const selectedAsset = character.assets.find((asset) => asset.id === selectedAssetId) ?? null
  const selectedTransform = selectedAssetId ? world[selectedAssetId] : undefined

  function pointFromPointer(event: { clientX: number; clientY: number }): Point {
    const rect = canvasRef.current?.getBoundingClientRect()
    if (!rect) return { x: 0, y: 0 }
    return { x: (event.clientX - rect.left) / zoom, y: (event.clientY - rect.top) / zoom }
  }

  function findSnapTarget(assetId: string, point: Point): string | null {
    if (!onAttachAsset || character.rig?.[assetId]) return null
    const threshold = clamp(Math.max(character.canvasWidth, character.canvasHeight) * 0.09, 24, 110)
    let nearest: { id: string; distance: number } | null = null
    for (const candidate of character.assets) {
      if (candidate.id === assetId || wouldCreateCycle(character, assetId, candidate.id)) continue
      const transform = world[candidate.id]
      if (!transform?.visible) continue
      const distance = Math.hypot(point.x - transform.x, point.y - transform.y)
      if (distance <= threshold && (!nearest || distance < nearest.distance)) {
        nearest = { id: candidate.id, distance }
      }
    }
    return nearest ? nearest.id : null
  }

  function beginDrag(event: React.PointerEvent, dragMode: DragMode, assetId: string) {
    if (playing) return
    event.stopPropagation()
    event.preventDefault()
    onSelectAsset(assetId)
    const origin = world[assetId]
    const rawOrigin = rawTransform(frame, assetId)
    const canvasElement = canvasRef.current
    if (!origin || !canvasElement) return

    const rect = canvasElement.getBoundingClientRect()
    const startX = event.clientX
    const startY = event.clientY
    const centerX = rect.left + origin.x * zoom
    const centerY = rect.top + origin.y * zoom
    const startAngle = Math.atan2(startY - centerY, startX - centerX)
    const startDistance = Math.hypot(startX - centerX, startY - centerY)
    const link = character.rig?.[assetId]
    const joint = getJointPosition(character, assetId, world)
    const jointX = joint ? rect.left + joint.x * zoom : centerX
    const jointY = joint ? rect.top + joint.y * zoom : centerY
    const jointStartAngle = Math.atan2(startY - jointY, startX - jointX)
    let snapTarget: string | null = null

    const onMove = (moveEvent: PointerEvent) => {
      if (dragMode === 'move') {
        if (link && joint) {
          const angle = Math.atan2(moveEvent.clientY - jointY, moveEvent.clientX - jointX)
          const degrees = ((angle - jointStartAngle) * 180) / Math.PI
          onUpdateTransform(assetId, {
            rotation: Math.round(normalizeDegrees(rawOrigin.rotation + degrees) * 10) / 10,
          })
        } else {
          const point = {
            x: Math.round((rawOrigin.x + (moveEvent.clientX - startX) / zoom) * 10) / 10,
            y: Math.round((rawOrigin.y + (moveEvent.clientY - startY) / zoom) * 10) / 10,
          }
          onUpdateTransform(assetId, point)
          if (mode === 'assembly' && snapEnabled) {
            snapTarget = findSnapTarget(assetId, point)
            setSnapTargetId(snapTarget)
          }
        }
      } else if (dragMode === 'scale') {
        const distance = Math.hypot(moveEvent.clientX - centerX, moveEvent.clientY - centerY)
        const factor = startDistance > 4 ? distance / startDistance : 1
        onUpdateTransform(assetId, {
          scaleX: clamp(Math.round(rawOrigin.scaleX * factor * 1000) / 1000, 0.01, 100),
          scaleY: clamp(Math.round(rawOrigin.scaleY * factor * 1000) / 1000, 0.01, 100),
        })
      } else {
        const angle = Math.atan2(moveEvent.clientY - centerY, moveEvent.clientX - centerX)
        let degrees = rawOrigin.rotation + ((angle - startAngle) * 180) / Math.PI
        if (moveEvent.shiftKey) degrees = Math.round(degrees / 15) * 15
        onUpdateTransform(assetId, { rotation: Math.round(normalizeDegrees(degrees) * 10) / 10 })
      }
    }

    const cleanup = () => {
      window.removeEventListener('pointermove', onMove)
      window.removeEventListener('pointerup', onUp)
      window.removeEventListener('pointercancel', onCancel)
      setSnapTargetId(null)
    }
    const onUp = () => {
      cleanup()
      if (dragMode === 'move' && mode === 'assembly' && snapEnabled && snapTarget) {
        onAttachAsset?.(assetId, snapTarget)
      }
    }
    const onCancel = () => cleanup()
    window.addEventListener('pointermove', onMove)
    window.addEventListener('pointerup', onUp, { once: true })
    window.addEventListener('pointercancel', onCancel, { once: true })
  }

  function beginJointDrag(event: React.PointerEvent, childId: string) {
    if (playing || mode !== 'assembly' || !onUpdateJoint) return
    event.stopPropagation()
    event.preventDefault()
    onSelectAsset(childId)
    const onMove = (moveEvent: PointerEvent) => onUpdateJoint(childId, pointFromPointer(moveEvent))
    const cleanup = () => {
      window.removeEventListener('pointermove', onMove)
      window.removeEventListener('pointerup', cleanup)
      window.removeEventListener('pointercancel', cleanup)
    }
    window.addEventListener('pointermove', onMove)
    window.addEventListener('pointerup', cleanup, { once: true })
    window.addEventListener('pointercancel', cleanup, { once: true })
  }

  const isChecker = character.background.mode === 'checker'
  const backgroundImage = isChecker
    ? 'linear-gradient(45deg, #d4d4d8 25%, transparent 25%), linear-gradient(-45deg, #d4d4d8 25%, transparent 25%), linear-gradient(45deg, transparent 75%, #d4d4d8 75%), linear-gradient(-45deg, transparent 75%, #d4d4d8 75%)'
    : mode === 'assembly' && character.background.mode !== 'image'
      ? 'linear-gradient(rgba(148,163,184,.07) 1px, transparent 1px), linear-gradient(90deg, rgba(148,163,184,.07) 1px, transparent 1px)'
      : undefined

  return (
    <div
      className="flex h-full w-full overflow-auto p-6 sm:p-8"
      onPointerDown={() => onSelectAsset(null)}
      onDragOver={(event) => event.preventDefault()}
      onDrop={(event) => {
        event.preventDefault()
        const assetId = event.dataTransfer.getData('application/x-spriteforge-asset')
        if (assetId && onDropAsset) onDropAsset(assetId, pointFromPointer(event))
      }}
      data-testid={`${mode}-canvas-viewport`}
    >
      <div
        ref={canvasRef}
        className="relative m-auto shrink-0 overflow-hidden rounded-sm shadow-2xl ring-1 ring-black/30"
        style={{
          width: cw,
          height: ch,
          backgroundColor: character.background.mode === 'solid' ? character.background.color : '#fafafa',
          backgroundImage,
          backgroundSize: isChecker
            ? `${16 * zoom}px ${16 * zoom}px`
            : mode === 'assembly'
              ? `${32 * zoom}px ${32 * zoom}px`
              : undefined,
          backgroundPosition: isChecker
            ? `0 0, 0 ${8 * zoom}px, ${8 * zoom}px ${-8 * zoom}px, ${-8 * zoom}px 0`
            : undefined,
        }}
        data-testid={`${mode}-canvas`}
      >
        {character.background.mode === 'video' && character.background.videoName && mode === 'animation' && (
          // Fundo da pasta fundos/: só toca na Animação; o .mp4 não entra no spritesheet (a CLI o usa no vídeo final).
          <video
            key={character.background.videoName}
            src={urlDoFundo(character.background.videoName)}
            autoPlay
            loop
            muted
            playsInline
            aria-hidden
            data-testid="background-video"
            className="pointer-events-none absolute inset-0 h-full w-full"
            style={{ objectFit: 'cover' }}
          />
        )}

        {character.background.mode === 'image' && character.background.imageSrc && (
          <img
            src={character.background.imageSrc}
            alt=""
            draggable={false}
            className="pointer-events-none absolute inset-0 h-full w-full"
            style={{ objectFit: 'fill' }}
          />
        )}

        {character.assets.map((asset, index) => {
          const transform = world[asset.id]
          if (!transform || !transform.visible) return null
          const image = getAssetImage(asset, transform.variant)
          return (
            <img
              key={asset.id}
              src={image.src}
              alt={asset.name}
              draggable={false}
              data-asset-id={asset.id}
              style={{
                position: 'absolute',
                left: transform.x * zoom,
                top: transform.y * zoom,
                width: image.width * zoom,
                height: image.height * zoom,
                transform: `translate(-50%, -50%) rotate(${transform.rotation}deg) scale(${transform.flipX ? -transform.scaleX : transform.scaleX}, ${transform.scaleY})`,
                opacity: transform.opacity,
                zIndex: index + 1,
                cursor: playing ? 'default' : character.rig?.[asset.id] ? 'grab' : 'move',
                pointerEvents: playing ? 'none' : 'auto',
                userSelect: 'none',
              }}
              onPointerDown={(event) => beginDrag(event, 'move', asset.id)}
            />
          )
        })}

        {showJoints && !playing && (
          <svg
            aria-label="Articulações do personagem"
            className="pointer-events-none absolute inset-0 z-[5000] h-full w-full overflow-visible"
          >
            {character.assets.map((asset) => {
              const link = character.rig?.[asset.id]
              const joint = getJointPosition(character, asset.id, world)
              const parent = link ? world[link.parentId] : null
              const child = world[asset.id]
              if (!link || !joint || !parent || !child) return null
              const selected = selectedAssetId === asset.id || selectedAssetId === link.parentId
              return (
                <g key={asset.id}>
                  <line
                    x1={parent.x * zoom}
                    y1={parent.y * zoom}
                    x2={joint.x * zoom}
                    y2={joint.y * zoom}
                    stroke={selected ? '#f59e0b' : '#38bdf8'}
                    strokeOpacity={selected ? 0.95 : 0.55}
                    strokeWidth={selected ? 2 : 1.25}
                    strokeDasharray="4 3"
                    vectorEffect="non-scaling-stroke"
                  />
                  <line
                    x1={joint.x * zoom}
                    y1={joint.y * zoom}
                    x2={child.x * zoom}
                    y2={child.y * zoom}
                    stroke={selected ? '#f59e0b' : '#38bdf8'}
                    strokeOpacity={selected ? 0.95 : 0.55}
                    strokeWidth={selected ? 2 : 1.25}
                    vectorEffect="non-scaling-stroke"
                  />
                  <circle
                    cx={joint.x * zoom}
                    cy={joint.y * zoom}
                    r={selected ? 6 : 4.5}
                    fill={selected ? '#f59e0b' : '#0ea5e9'}
                    stroke="#f8fafc"
                    strokeWidth={1.5}
                    vectorEffect="non-scaling-stroke"
                    style={{ pointerEvents: mode === 'assembly' ? 'auto' : 'none', cursor: 'crosshair' }}
                    onPointerDown={(event) => beginJointDrag(event, asset.id)}
                  />
                </g>
              )
            })}
            {snapTargetId && world[snapTargetId] && (
              <circle
                cx={world[snapTargetId].x * zoom}
                cy={world[snapTargetId].y * zoom}
                r={Math.max(18, 30 * zoom)}
                fill="none"
                stroke="#f59e0b"
                strokeWidth={2}
                strokeDasharray="5 4"
                vectorEffect="non-scaling-stroke"
              />
            )}
          </svg>
        )}

        {selectedAsset && selectedTransform && !playing && (
          <div
            className="pointer-events-none absolute"
            style={{
              left: selectedTransform.x * zoom,
              top: selectedTransform.y * zoom,
              width: Math.abs(selectedTransform.scaleX) * selectedAsset.width * zoom,
              height: selectedTransform.scaleY * selectedAsset.height * zoom,
              transform: `translate(-50%, -50%) rotate(${selectedTransform.rotation}deg)`,
              zIndex: 9999,
            }}
          >
            <div className="absolute inset-0 border border-amber-400" />
            <div className="absolute left-1/2 top-0 h-5 w-px -translate-x-1/2 -translate-y-5 bg-amber-400" />
            <button
              type="button"
              aria-label="Rotacionar asset"
              title="Arraste para rotacionar (Shift para 15°)"
              className="pointer-events-auto absolute left-1/2 h-3.5 w-3.5 -translate-x-1/2 -translate-y-7 cursor-grab rounded-full border-2 border-white bg-amber-400 shadow"
              onPointerDown={(event) => beginDrag(event, 'rotate', selectedAsset.id)}
            />
            <button
              type="button"
              aria-label="Escalar asset"
              title="Arraste para escalar"
              className="pointer-events-auto absolute -bottom-1.5 -right-1.5 h-3.5 w-3.5 cursor-nwse-resize rounded-sm border-2 border-white bg-amber-400 shadow"
              onPointerDown={(event) => beginDrag(event, 'scale', selectedAsset.id)}
            />
          </div>
        )}
      </div>
    </div>
  )
}
