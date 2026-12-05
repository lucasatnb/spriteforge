'use client'

import { useEffect, useRef, useState } from 'react'
import { ArrowRight, Maximize, ZoomIn, ZoomOut } from 'lucide-react'
import { AssemblyLibrary } from './assembly-library'
import { RigPanel } from './rig-panel'
import { SpriteCanvas } from './sprite-canvas'
import { countRigLinks } from './rig'
import { clamp } from './utils'
import type { Character, Frame, Point, Transform } from './types'

type AssemblyViewProps = {
  character: Character
  frame: Frame
  selectedAssetId: string | null
  onSelectAsset: (id: string | null) => void
  onUpdateTransform: (assetId: string, patch: Partial<Transform>) => void
  onImportFiles: (files: FileList) => void
  onDeleteAsset: (id: string) => void
  onMoveAsset: (id: string, direction: -1 | 1) => void
  onAttachAsset: (childId: string, parentId: string) => void
  onDetachAsset: (childId: string) => void
  onUpdateJoint: (childId: string, point: Point) => void
  onDropAsset: (assetId: string, point: Point) => void
  onEnterAnimation: () => void
}

export function AssemblyView({
  character,
  frame,
  selectedAssetId,
  onSelectAsset,
  onUpdateTransform,
  onImportFiles,
  onDeleteAsset,
  onMoveAsset,
  onAttachAsset,
  onDetachAsset,
  onUpdateJoint,
  onDropAsset,
  onEnterAnimation,
}: AssemblyViewProps) {
  const viewportRef = useRef<HTMLDivElement>(null)
  const [zoom, setZoom] = useState(() => clamp(520 / character.canvasHeight, 0.25, 4))
  const [showJoints, setShowJoints] = useState(true)
  const [snapEnabled, setSnapEnabled] = useState(true)
  const connectionCount = countRigLinks(character)

  function fitZoom() {
    const element = viewportRef.current
    if (!element) return
    const nextZoom = Math.min(
      (element.clientWidth - 72) / character.canvasWidth,
      (element.clientHeight - 72) / character.canvasHeight,
    )
    setZoom(clamp(nextZoom, 0.25, 4))
  }

  useEffect(() => {
    const element = viewportRef.current
    const frame = window.requestAnimationFrame(fitZoom)
    const observer = element ? new ResizeObserver(fitZoom) : null
    if (element && observer) observer.observe(element)
    window.addEventListener('resize', fitZoom)
    return () => {
      window.cancelAnimationFrame(frame)
      observer?.disconnect()
      window.removeEventListener('resize', fitZoom)
    }
    // A montagem deve se ajustar ao trocar de personagem ou de viewport.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [character.id, character.canvasWidth, character.canvasHeight])

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <div className="flex flex-wrap items-center gap-3 border-b border-neutral-800 bg-neutral-900 px-3 py-2.5 sm:px-4">
        <div>
          <h2 className="text-sm font-semibold text-neutral-100">Montagem do personagem</h2>
          <p className="mt-0.5 text-[11px] text-neutral-500">Conecte as peças antes de criar os movimentos.</p>
        </div>
        <div className="ml-auto flex items-center gap-1">
          <ToolButton label="Diminuir zoom" onClick={() => setZoom((value) => clamp(value / 1.25, 0.25, 4))}><ZoomOut className="h-4 w-4" /></ToolButton>
          <span className="w-12 text-center text-[11px] tabular-nums text-neutral-400">{Math.round(zoom * 100)}%</span>
          <ToolButton label="Aumentar zoom" onClick={() => setZoom((value) => clamp(value * 1.25, 0.25, 4))}><ZoomIn className="h-4 w-4" /></ToolButton>
          <ToolButton label="Ajustar personagem à tela" onClick={fitZoom}><Maximize className="h-4 w-4" /></ToolButton>
        </div>
      </div>

      <div className="flex min-h-0 flex-1 flex-col lg:flex-row">
        <AssemblyLibrary
          character={character}
          selectedAssetId={selectedAssetId}
          onSelectAsset={onSelectAsset}
          onImportFiles={onImportFiles}
          onDeleteAsset={onDeleteAsset}
          onMoveAsset={onMoveAsset}
          onUpdateTransform={onUpdateTransform}
        />
        <main ref={viewportRef} className="min-h-[420px] min-w-0 flex-1 bg-neutral-950/60 lg:min-h-0">
          <SpriteCanvas
            character={character}
            frame={frame}
            zoom={zoom}
            playing={false}
            selectedAssetId={selectedAssetId}
            onSelectAsset={onSelectAsset}
            onUpdateTransform={onUpdateTransform}
            mode="assembly"
            showJoints={showJoints}
            snapEnabled={snapEnabled}
            onAttachAsset={onAttachAsset}
            onUpdateJoint={onUpdateJoint}
            onDropAsset={onDropAsset}
          />
        </main>
        <RigPanel
          character={character}
          frame={frame}
          selectedAssetId={selectedAssetId}
          showJoints={showJoints}
          snapEnabled={snapEnabled}
          onSelectAsset={onSelectAsset}
          onAttachAsset={onAttachAsset}
          onDetachAsset={onDetachAsset}
          onUpdateTransform={onUpdateTransform}
          onToggleJoints={() => setShowJoints((value) => !value)}
          onToggleSnap={() => setSnapEnabled((value) => !value)}
        />
      </div>

      <footer className="flex flex-wrap items-center gap-3 border-t border-neutral-800 bg-neutral-900 px-3 py-3 sm:px-4">
        <div className="flex items-center gap-2 text-xs text-neutral-400">
          <span className="flex h-7 w-7 items-center justify-center rounded-md bg-emerald-400/10 text-emerald-300">{connectionCount}</span>
          <span><strong className="font-medium text-neutral-200">{connectionCount} conexões</strong> mantêm o boneco articulado.</span>
        </div>
        <button
          type="button"
          data-testid="start-animation"
          onClick={onEnterAnimation}
          className="ml-auto flex h-9 items-center gap-2 rounded-md bg-amber-400 px-4 text-xs font-bold text-neutral-950 transition-colors hover:bg-amber-300"
        >
          Começar a animar
          <ArrowRight className="h-4 w-4" aria-hidden />
        </button>
      </footer>
    </div>
  )
}

function ToolButton({ label, onClick, children }: { label: string; onClick: () => void; children: React.ReactNode }) {
  return (
    <button type="button" title={label} aria-label={label} onClick={onClick} className="flex h-8 w-8 items-center justify-center rounded-md text-neutral-400 transition-colors hover:bg-neutral-800 hover:text-neutral-100">
      {children}
    </button>
  )
}
