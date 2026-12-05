'use client'

import { useRef } from 'react'
import { ChevronDown, ChevronUp, Eye, EyeOff, ImagePlus, Link2, Trash2 } from 'lucide-react'
import type { Character, Transform } from './types'

type AssemblyLibraryProps = {
  character: Character
  selectedAssetId: string | null
  onSelectAsset: (id: string | null) => void
  onImportFiles: (files: FileList) => void
  onDeleteAsset: (id: string) => void
  onMoveAsset: (id: string, direction: -1 | 1) => void
  onUpdateTransform: (assetId: string, patch: Partial<Transform>) => void
}

export function AssemblyLibrary({
  character,
  selectedAssetId,
  onSelectAsset,
  onImportFiles,
  onDeleteAsset,
  onMoveAsset,
  onUpdateTransform,
}: AssemblyLibraryProps) {
  const fileInputRef = useRef<HTMLInputElement>(null)

  return (
    <aside className="flex max-h-60 w-full shrink-0 flex-col border-b border-neutral-800 bg-neutral-900 lg:max-h-none lg:w-64 lg:border-b-0 lg:border-r">
      <div className="border-b border-neutral-800 p-3">
        <div className="flex items-center justify-between gap-2">
          <div>
            <h2 className="text-xs font-semibold uppercase tracking-[0.12em] text-neutral-300">Peças</h2>
            <p className="mt-1 text-[10px] text-neutral-500">{character.assets.length} assets no personagem</p>
          </div>
          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            className="flex h-8 items-center gap-1.5 rounded-md bg-amber-400 px-2.5 text-xs font-semibold text-neutral-950 transition-colors hover:bg-amber-300"
          >
            <ImagePlus className="h-3.5 w-3.5" aria-hidden />
            Importar
          </button>
          <input
            ref={fileInputRef}
            type="file"
            accept="image/*"
            multiple
            className="hidden"
            onChange={(event) => {
              if (event.target.files?.length) onImportFiles(event.target.files)
              event.target.value = ''
            }}
          />
        </div>
        <p className="mt-3 text-[11px] leading-relaxed text-neutral-500">
          Clique para selecionar ou arraste uma peça para reposicioná-la no canvas.
        </p>
      </div>

      <ul className="min-h-0 flex-1 space-y-1 overflow-y-auto p-2">
        {character.assets.map((asset, index) => {
          const selected = asset.id === selectedAssetId
          const transform = character.animations[0]?.frames[0]?.transforms[asset.id]
          const linked = Boolean(character.rig?.[asset.id])
          return (
            <li
              key={asset.id}
              draggable
              onDragStart={(event) => {
                event.dataTransfer.setData('application/x-spriteforge-asset', asset.id)
                event.dataTransfer.effectAllowed = 'move'
              }}
              className={`group flex items-center gap-1.5 rounded-lg border px-1.5 py-1.5 transition-colors ${
                selected ? 'border-amber-400/70 bg-amber-400/10' : 'border-transparent hover:bg-neutral-800'
              }`}
            >
              <button
                type="button"
                onClick={() => onSelectAsset(selected ? null : asset.id)}
                className="flex min-w-0 flex-1 items-center gap-2 text-left"
                aria-pressed={selected}
              >
                <span className="flex h-9 w-9 shrink-0 items-center justify-center overflow-hidden rounded-md border border-neutral-700 bg-neutral-950">
                  <img src={asset.src} alt="" className="max-h-full max-w-full object-contain" draggable={false} />
                </span>
                <span className="min-w-0 flex-1">
                  <span className="flex items-center gap-1 truncate text-xs font-medium text-neutral-200">
                    {asset.name}
                    {linked && <Link2 className="h-3 w-3 shrink-0 text-sky-400" aria-label="Conectada" />}
                  </span>
                  <span className="mt-0.5 block text-[10px] text-neutral-500">
                    {asset.width} × {asset.height}px
                  </span>
                </span>
              </button>
              <div className="flex shrink-0 items-center gap-0.5">
                <SmallButton
                  label={transform?.visible ? `Ocultar ${asset.name}` : `Mostrar ${asset.name}`}
                  onClick={() => onUpdateTransform(asset.id, { visible: !transform?.visible })}
                >
                  {transform?.visible ? <Eye className="h-3.5 w-3.5" /> : <EyeOff className="h-3.5 w-3.5" />}
                </SmallButton>
                <SmallButton label={`Subir camada de ${asset.name}`} onClick={() => onMoveAsset(asset.id, 1)} disabled={index === character.assets.length - 1}>
                  <ChevronUp className="h-3.5 w-3.5" />
                </SmallButton>
                <SmallButton label={`Descer camada de ${asset.name}`} onClick={() => onMoveAsset(asset.id, -1)} disabled={index === 0}>
                  <ChevronDown className="h-3.5 w-3.5" />
                </SmallButton>
                <SmallButton label={`Excluir ${asset.name}`} onClick={() => onDeleteAsset(asset.id)}>
                  <Trash2 className="h-3.5 w-3.5" />
                </SmallButton>
              </div>
            </li>
          )
        })}
        {character.assets.length === 0 && (
          <li className="rounded-lg border border-dashed border-neutral-700 p-4 text-center text-xs leading-relaxed text-neutral-500">
            Nenhuma peça ainda.<br />Importe PNGs para começar a montar.
          </li>
        )}
      </ul>
      <div className="border-t border-neutral-800 px-3 py-2.5 text-[10px] text-neutral-500">
        <span className="mr-1 inline-block h-1.5 w-1.5 rounded-full bg-sky-400" />
        Peças com o ícone de elo possuem articulação.
      </div>
    </aside>
  )
}

function SmallButton({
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
      className="flex h-6 w-6 items-center justify-center rounded text-neutral-500 transition-colors hover:bg-neutral-700 hover:text-neutral-100 disabled:cursor-not-allowed disabled:opacity-20"
    >
      {children}
    </button>
  )
}
