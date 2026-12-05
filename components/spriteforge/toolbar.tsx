'use client'

import {
  Download,
  Maximize,
  Pause,
  Play,
  Repeat,
  ZoomIn,
  ZoomOut,
} from 'lucide-react'

type ToolbarProps = {
  playing: boolean
  fps: number
  loop: boolean
  zoom: number
  onTogglePlay: () => void
  onFpsChange: (fps: number) => void
  onToggleLoop: () => void
  onZoomChange: (zoom: number) => void
  onFitZoom: () => void
  onExportSpritesheet: () => void
}

export function Toolbar({
  playing,
  fps,
  loop,
  zoom,
  onTogglePlay,
  onFpsChange,
  onToggleLoop,
  onZoomChange,
  onFitZoom,
  onExportSpritesheet,
}: ToolbarProps) {
  return (
    <div className="flex flex-wrap items-center gap-2 border-b border-neutral-800 bg-neutral-900 px-3 py-2 sm:px-4">
      <span className="mr-2 text-xs font-semibold uppercase tracking-[0.12em] text-neutral-400">Timeline</span>
      <div className="flex items-center gap-1">
        <button
          type="button"
          onClick={onTogglePlay}
          aria-label={playing ? 'Pausar animação' : 'Reproduzir animação'}
          title={playing ? 'Pausar (Espaço)' : 'Reproduzir (Espaço)'}
          className="flex h-8 w-8 items-center justify-center rounded-md bg-amber-400 text-neutral-950 transition-colors hover:bg-amber-300"
        >
          {playing ? <Pause className="h-4 w-4" /> : <Play className="h-4 w-4" />}
        </button>
        <label className="ml-1 flex items-center gap-1.5 text-xs text-neutral-400">
          FPS
          <input
            type="number"
            aria-label="Quadros por segundo"
            min={1}
            max={60}
            value={fps}
            onChange={(event) => onFpsChange(Number(event.target.value))}
            className="h-8 w-14 rounded-md border border-neutral-700 bg-neutral-800 px-2 text-sm text-neutral-100 outline-none focus:border-amber-400"
          />
        </label>
        <button
          type="button"
          onClick={onToggleLoop}
          aria-label={loop ? 'Desativar loop' : 'Ativar loop'}
          aria-pressed={loop}
          title="Loop"
          className={`flex h-8 w-8 items-center justify-center rounded-md transition-colors ${loop ? 'bg-amber-400/15 text-amber-300' : 'text-neutral-500 hover:bg-neutral-800'}`}
        >
          <Repeat className="h-4 w-4" />
        </button>
      </div>

      <div className="mx-1 h-5 w-px bg-neutral-700" aria-hidden />
      <div className="flex items-center gap-1">
        <ToolButton label="Diminuir zoom" onClick={() => onZoomChange(zoom / 1.5)}><ZoomOut className="h-4 w-4" /></ToolButton>
        <span className="w-12 text-center text-xs tabular-nums text-neutral-400">{Math.round(zoom * 100)}%</span>
        <ToolButton label="Aumentar zoom" onClick={() => onZoomChange(zoom * 1.5)}><ZoomIn className="h-4 w-4" /></ToolButton>
        <ToolButton label="Ajustar à tela" onClick={onFitZoom}><Maximize className="h-4 w-4" /></ToolButton>
      </div>

      <button
        type="button"
        onClick={onExportSpritesheet}
        className="ml-auto flex h-8 items-center gap-1.5 rounded-md border border-neutral-700 bg-neutral-800 px-2.5 text-xs font-medium text-neutral-200 transition-colors hover:bg-neutral-700"
      >
        <Download className="h-3.5 w-3.5" aria-hidden />
        Exportar spritesheet
      </button>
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
