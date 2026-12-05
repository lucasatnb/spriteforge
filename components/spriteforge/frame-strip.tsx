'use client'

import { ChevronLeft, ChevronRight, Copy, Plus, Trash2 } from 'lucide-react'
import type { Animation, Character } from './types'
import { FramePreview } from './frame-preview'

type FrameStripProps = {
  character: Character
  animation: Animation
  activeFrameIndex: number
  playing: boolean
  onSelectFrame: (index: number) => void
  onDuplicateFrame: (index: number) => void
  onDeleteFrame: (index: number) => void
  onMoveFrame: (index: number, direction: -1 | 1) => void
  onAddBlankFrame: () => void
}

export function FrameStrip({
  character,
  animation,
  activeFrameIndex,
  playing,
  onSelectFrame,
  onDuplicateFrame,
  onDeleteFrame,
  onMoveFrame,
  onAddBlankFrame,
}: FrameStripProps) {
  return (
    <div className="border-t border-neutral-800 bg-neutral-950 px-3 py-2.5">
      <div className="flex items-center gap-2">
        <span className="shrink-0 text-xs font-semibold uppercase tracking-wide text-neutral-500">
          Frames ({animation.frames.length})
        </span>
        <div className="flex shrink-0 items-center gap-1">
          <button
            type="button"
            onClick={() => onDuplicateFrame(activeFrameIndex)}
            className="flex h-8 items-center gap-1.5 rounded-md bg-sky-600 px-3 text-xs font-semibold text-white transition-colors hover:bg-sky-500"
            title="Adicionar um novo frame com uma cópia completa do frame atual (Ctrl+D)"
          >
            <Copy className="h-3.5 w-3.5" aria-hidden />
            Duplicar frame
          </button>
          <button
            type="button"
            onClick={onAddBlankFrame}
            className="flex h-8 items-center gap-1.5 rounded-md border border-neutral-700 bg-neutral-800 px-3 text-xs font-medium text-neutral-300 transition-colors hover:bg-neutral-700"
            title="Adicionar um frame vazio"
          >
            <Plus className="h-3.5 w-3.5" aria-hidden />
            Vazio
          </button>
        </div>
        <div className="h-px flex-1 bg-neutral-800" aria-hidden />
      </div>

      <div className="mt-2 flex items-start gap-2 overflow-x-auto pb-1">
        {animation.frames.map((frame, index) => {
          const active = index === activeFrameIndex
          return (
            <div key={frame.id} className="group/frame relative shrink-0">
              <button
                type="button"
                onClick={() => onSelectFrame(index)}
                aria-label={`Frame ${index + 1}${active ? ' (selecionado)' : ''}`}
                aria-pressed={active}
                className={`flex flex-col items-center gap-1 rounded-lg border p-1.5 transition-colors ${
                  active
                    ? 'border-sky-500 bg-sky-500/10'
                    : 'border-neutral-800 bg-neutral-900 hover:border-neutral-600'
                }`}
              >
                <FramePreview character={character} frame={frame} size={56} />
                <span
                  className={`text-[10px] font-semibold tabular-nums ${active ? 'text-sky-400' : 'text-neutral-500'}`}
                >
                  {index + 1}
                </span>
              </button>

              {!playing && (
                <div className="absolute -top-1.5 right-0 flex gap-0.5 opacity-0 transition-opacity group-hover/frame:opacity-100">
                  <MiniBtn label={`Duplicar frame ${index + 1}`} onClick={() => onDuplicateFrame(index)}>
                    <Copy className="h-3 w-3" />
                  </MiniBtn>
                  <MiniBtn label={`Excluir frame ${index + 1}`} onClick={() => onDeleteFrame(index)}>
                    <Trash2 className="h-3 w-3" />
                  </MiniBtn>
                </div>
              )}

              {!playing && active && animation.frames.length > 1 && (
                <div className="absolute -bottom-2 left-1/2 flex -translate-x-1/2 gap-0.5">
                  <MiniBtn
                    label="Mover frame para a esquerda"
                    onClick={() => onMoveFrame(index, -1)}
                    disabled={index === 0}
                  >
                    <ChevronLeft className="h-3 w-3" />
                  </MiniBtn>
                  <MiniBtn
                    label="Mover frame para a direita"
                    onClick={() => onMoveFrame(index, 1)}
                    disabled={index === animation.frames.length - 1}
                  >
                    <ChevronRight className="h-3 w-3" />
                  </MiniBtn>
                </div>
              )}
            </div>
          )
        })}
      </div>
    </div>
  )
}

function MiniBtn({
  label,
  onClick,
  disabled,
  children,
}: {
  label: string
  onClick: () => void
  disabled?: boolean
  children: React.ReactNode
}) {
  return (
    <button
      type="button"
      title={label}
      aria-label={label}
      onClick={onClick}
      disabled={disabled}
      className="flex h-5 w-5 items-center justify-center rounded border border-neutral-700 bg-neutral-800 text-neutral-300 shadow transition-colors hover:bg-neutral-700 disabled:cursor-not-allowed disabled:opacity-30"
    >
      {children}
    </button>
  )
}
