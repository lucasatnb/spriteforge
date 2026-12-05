'use client'

import { useRef } from 'react'
import {
  ChevronDown,
  ChevronUp,
  Eye,
  EyeOff,
  FlipHorizontal2,
  ImagePlus,
  Link2,
  LockKeyhole,
  Trash2,
  X,
} from 'lucide-react'
import { getWorldTransforms } from './rig'
import type { Character, Frame, Transform } from './types'
import { MAX_ASSET_IMAGES, getAssetImage, getAssetImages } from './utils'

type AssetPanelProps = {
  character: Character
  frame: Frame
  selectedAssetId: string | null
  defaultScale: number
  globalScale: number
  onSelectAsset: (id: string | null) => void
  onImportFiles: (files: FileList) => void
  onDeleteAsset: (id: string) => void
  onAddVariants: (assetId: string, files: FileList) => void
  onRemoveVariant: (assetId: string, index: number) => void
  onMoveAsset: (id: string, direction: -1 | 1) => void
  onUpdateTransform: (assetId: string, patch: Partial<Transform>) => void
  onSetDefaultScale: (value: number) => void
  onSetGlobalScale: (value: number) => void
  onApplyGlobalScale: (scope: 'frame' | 'all') => void
  onMultiplyAllScales: (factor: number) => void
}

export function AssetPanel({
  character,
  frame,
  selectedAssetId,
  defaultScale,
  globalScale,
  onSelectAsset,
  onImportFiles,
  onDeleteAsset,
  onAddVariants,
  onRemoveVariant,
  onMoveAsset,
  onUpdateTransform,
  onSetDefaultScale,
  onSetGlobalScale,
  onApplyGlobalScale,
  onMultiplyAllScales,
}: AssetPanelProps) {
  const fileInputRef = useRef<HTMLInputElement>(null)
  const variantInputRef = useRef<HTMLInputElement>(null)
  const world = getWorldTransforms(character, frame)
  const selectedAsset = character.assets.find((asset) => asset.id === selectedAssetId) ?? null
  const selectedTransform = selectedAssetId ? world[selectedAssetId] : undefined
  const selectedRaw = selectedAssetId ? frame.transforms[selectedAssetId] : undefined
  const selectedImages = selectedAsset ? getAssetImages(selectedAsset) : []
  const currentVariant = selectedRaw?.variant && selectedRaw.variant < selectedImages.length ? selectedRaw.variant : 0
  const selectedLink = selectedAssetId ? character.rig?.[selectedAssetId] : undefined
  const parentName = selectedLink
    ? character.assets.find((asset) => asset.id === selectedLink.parentId)?.name
    : null

  return (
    <aside className="flex w-72 shrink-0 flex-col overflow-y-auto border-l border-neutral-800 bg-neutral-900">
      <section className="border-b border-neutral-800 p-3">
        <div className="flex items-center justify-between">
          <h2 className="text-xs font-semibold uppercase tracking-wide text-neutral-400">Assets ({character.assets.length})</h2>
          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            className="flex h-7 items-center gap-1.5 rounded-md bg-amber-400 px-2.5 text-xs font-semibold text-neutral-950 transition-colors hover:bg-amber-300"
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

        <ul className="mt-2 flex flex-col gap-1">
          {character.assets.map((asset, index) => {
            const transform = world[asset.id]
            const selected = asset.id === selectedAssetId
            return (
              <li key={asset.id} className={`flex items-center gap-2 rounded-md border px-2 py-1.5 ${selected ? 'border-amber-400 bg-amber-400/10' : 'border-transparent hover:bg-neutral-800'}`}>
                <button type="button" onClick={() => onSelectAsset(selected ? null : asset.id)} className="flex min-w-0 flex-1 items-center gap-2 text-left">
                  <span className="flex h-8 w-8 shrink-0 items-center justify-center overflow-hidden rounded bg-neutral-800">
                    <img src={getAssetImage(asset, transform?.variant).src} alt="" className="max-h-full max-w-full object-contain" />
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="flex items-center gap-1 truncate text-xs font-medium text-neutral-200">
                      {asset.name}
                      {character.rig?.[asset.id] && <Link2 className="h-3 w-3 shrink-0 text-sky-400" aria-label="Conectada" />}
                    </span>
                    <span className="block text-[10px] text-neutral-500">{asset.width}×{asset.height}</span>
                  </span>
                </button>
                <div className="flex shrink-0 items-center gap-0.5">
                  <SmallButton label={transform?.visible ? 'Ocultar neste frame' : 'Mostrar neste frame'} onClick={() => onUpdateTransform(asset.id, { visible: !frame.transforms[asset.id]?.visible })}>
                    {transform?.visible ? <Eye className="h-3.5 w-3.5" /> : <EyeOff className="h-3.5 w-3.5 text-neutral-600" />}
                  </SmallButton>
                  <SmallButton label="Subir camada" onClick={() => onMoveAsset(asset.id, 1)} disabled={index === character.assets.length - 1}><ChevronUp className="h-3.5 w-3.5" /></SmallButton>
                  <SmallButton label="Descer camada" onClick={() => onMoveAsset(asset.id, -1)} disabled={index === 0}><ChevronDown className="h-3.5 w-3.5" /></SmallButton>
                  <SmallButton label={`Excluir asset ${asset.name}`} onClick={() => onDeleteAsset(asset.id)}><Trash2 className="h-3.5 w-3.5" /></SmallButton>
                </div>
              </li>
            )
          })}
          {character.assets.length === 0 && <li className="rounded-md border border-dashed border-neutral-700 p-3 text-center text-xs text-neutral-500">Nenhum asset. Importe imagens para começar.</li>}
        </ul>
      </section>

      <section className="border-b border-neutral-800 p-3">
        <h2 className="text-xs font-semibold uppercase tracking-wide text-neutral-400">Escala de todos os assets</h2>
        <div className="mt-2 flex items-center gap-2">
          <input type="number" aria-label="Escala para todos os assets" min={0.01} step={0.1} value={globalScale} onChange={(event) => onSetGlobalScale(Number(event.target.value))} className="h-8 w-20 rounded-md border border-neutral-700 bg-neutral-800 px-2 text-sm text-neutral-100 outline-none focus:border-amber-400" />
          <button type="button" onClick={() => onApplyGlobalScale('frame')} className="h-8 flex-1 rounded-md border border-neutral-700 bg-neutral-800 px-2 text-xs font-medium text-neutral-200 transition-colors hover:bg-neutral-700" title="Define a escala de todos os assets no frame atual">No frame</button>
          <button type="button" onClick={() => onApplyGlobalScale('all')} className="h-8 flex-1 rounded-md border border-neutral-700 bg-neutral-800 px-2 text-xs font-medium text-neutral-200 transition-colors hover:bg-neutral-700" title="Define a escala de todos os assets em todos os frames deste movimento">Em todos</button>
        </div>
        <div className="mt-1.5 flex items-center gap-2">
          <button type="button" onClick={() => onMultiplyAllScales(2)} className="h-7 flex-1 rounded-md border border-neutral-700 bg-neutral-800 text-xs font-medium text-neutral-300 transition-colors hover:bg-neutral-700">×2 no frame</button>
          <button type="button" onClick={() => onMultiplyAllScales(0.5)} className="h-7 flex-1 rounded-md border border-neutral-700 bg-neutral-800 text-xs font-medium text-neutral-300 transition-colors hover:bg-neutral-700">÷2 no frame</button>
        </div>
        <div className="mt-3 flex items-center justify-between gap-2">
          <label htmlFor="default-scale" className="text-xs text-neutral-400">Escala padrão (novos assets)</label>
          <input id="default-scale" type="number" min={0.01} step={0.1} value={defaultScale} onChange={(event) => onSetDefaultScale(Number(event.target.value))} className="h-8 w-20 rounded-md border border-neutral-700 bg-neutral-800 px-2 text-sm text-neutral-100 outline-none focus:border-amber-400" />
        </div>
      </section>

      <section className="p-3">
        <h2 className="text-xs font-semibold uppercase tracking-wide text-neutral-400">Propriedades do asset</h2>
        {selectedAsset && selectedTransform && selectedRaw ? (
          <div className="mt-2 flex flex-col gap-2">
            <p className="truncate text-sm font-medium text-neutral-100">{selectedAsset.name}</p>
            {selectedLink && (
              <p className="flex items-start gap-1.5 rounded-md bg-sky-400/5 p-2 text-[10px] leading-relaxed text-sky-200/70">
                <LockKeyhole className="mt-0.5 h-3 w-3 shrink-0" aria-hidden />
                Conectada a {parentName ?? 'peça pai'}. A posição acompanha a articulação.
              </p>
            )}
            <div className="grid grid-cols-2 gap-2">
              <NumberField label="X" value={selectedTransform.x} step={1} disabled={Boolean(selectedLink)} onChange={(value) => onUpdateTransform(selectedAsset.id, { x: value })} />
              <NumberField label="Y" value={selectedTransform.y} step={1} disabled={Boolean(selectedLink)} onChange={(value) => onUpdateTransform(selectedAsset.id, { y: value })} />
              <NumberField label="Escala X" value={selectedRaw.scaleX} step={0.1} min={0.01} onChange={(value) => onUpdateTransform(selectedAsset.id, { scaleX: value })} />
              <NumberField label="Escala Y" value={selectedRaw.scaleY} step={0.1} min={0.01} onChange={(value) => onUpdateTransform(selectedAsset.id, { scaleY: value })} />
              <NumberField label="Rotação (°)" value={selectedRaw.rotation} step={1} onChange={(value) => onUpdateTransform(selectedAsset.id, { rotation: value })} />
              <NumberField label="Opacidade" value={selectedRaw.opacity} step={0.05} min={0} max={1} onChange={(value) => onUpdateTransform(selectedAsset.id, { opacity: value })} />
            </div>
            <div className="flex items-center gap-2">
              <button type="button" onClick={() => onUpdateTransform(selectedAsset.id, { flipX: !selectedRaw.flipX })} className={`flex h-8 flex-1 items-center justify-center gap-1.5 rounded-md border text-xs font-medium transition-colors ${selectedRaw.flipX ? 'border-amber-400 bg-amber-400/10 text-amber-300' : 'border-neutral-700 bg-neutral-800 text-neutral-300 hover:bg-neutral-700'}`}>
                <FlipHorizontal2 className="h-3.5 w-3.5" aria-hidden />Espelhar
              </button>
              <button type="button" onClick={() => onUpdateTransform(selectedAsset.id, { visible: !selectedRaw.visible })} className="flex h-8 flex-1 items-center justify-center gap-1.5 rounded-md border border-neutral-700 bg-neutral-800 text-xs font-medium text-neutral-300 transition-colors hover:bg-neutral-700">
                {selectedRaw.visible ? <Eye className="h-3.5 w-3.5" /> : <EyeOff className="h-3.5 w-3.5" />}
                {selectedRaw.visible ? 'Visível' : 'Oculto'}
              </button>
            </div>
            <div className="flex flex-col gap-1.5 border-t border-neutral-800 pt-2">
              <div className="flex items-center justify-between gap-2">
                <span className="text-[10px] font-medium uppercase tracking-wide text-neutral-500">
                  Variações ({selectedImages.length}/{MAX_ASSET_IMAGES})
                </span>
                <button
                  type="button"
                  data-testid="add-variants"
                  disabled={selectedImages.length >= MAX_ASSET_IMAGES}
                  onClick={() => variantInputRef.current?.click()}
                  className="flex h-6 items-center gap-1 rounded-md border border-neutral-700 bg-neutral-800 px-2 text-[11px] font-medium text-neutral-200 transition-colors hover:bg-neutral-700 disabled:cursor-not-allowed disabled:opacity-40"
                >
                  <ImagePlus className="h-3 w-3" aria-hidden />
                  Adicionar
                </button>
                <input
                  ref={variantInputRef}
                  type="file"
                  accept="image/*"
                  multiple
                  className="hidden"
                  onChange={(event) => {
                    if (event.target.files?.length) onAddVariants(selectedAsset.id, event.target.files)
                    event.target.value = ''
                  }}
                />
              </div>
              <div className="grid max-h-56 grid-cols-5 gap-1 overflow-y-auto pr-0.5">
                {selectedImages.map((image, index) => (
                  <div key={`${index}-${image.src.length}`} className="group relative">
                    <button
                      type="button"
                      onClick={() => onUpdateTransform(selectedAsset.id, { variant: index })}
                      title={`Imagem ${index + 1}${index === 0 ? ' (principal)' : ''}${index < 10 ? ` — tecla ${(index + 1) % 10}` : ''}`}
                      aria-pressed={currentVariant === index}
                      className={`relative flex aspect-square w-full items-center justify-center overflow-hidden rounded border p-0.5 transition-colors ${currentVariant === index ? 'border-amber-400 bg-amber-400/10' : 'border-neutral-700 bg-neutral-800 hover:border-neutral-500'}`}
                    >
                      <img src={image.src} alt="" draggable={false} className="max-h-full max-w-full object-contain" />
                      <span className="absolute left-0.5 top-0 text-[9px] font-semibold text-neutral-400">{index + 1}</span>
                    </button>
                    {index > 0 && (
                      <button
                        type="button"
                        title={`Remover imagem ${index + 1}`}
                        aria-label={`Remover imagem ${index + 1}`}
                        onClick={() => onRemoveVariant(selectedAsset.id, index)}
                        className="absolute -right-1 -top-1 hidden h-4 w-4 items-center justify-center rounded-full bg-neutral-700 text-neutral-200 hover:bg-red-500 group-hover:flex"
                      >
                        <X className="h-2.5 w-2.5" aria-hidden />
                      </button>
                    )}
                  </div>
                ))}
              </div>
              <p className="text-[11px] leading-relaxed text-neutral-500">
                Escolha a imagem deste frame pela miniatura (as teclas 1–9 e 0 valem para as dez primeiras). Todas usam o mesmo encaixe; use o mesmo tamanho de arquivo para o centro não mudar.
              </p>
            </div>
            <p className="text-[11px] leading-relaxed text-neutral-500">
              {selectedLink ? 'Arraste a peça no canvas para girar em torno do encaixe. Use a alça superior para rotação livre.' : 'Arraste o asset no canvas para mover. Use a alça no canto para escalar e a superior para rotacionar.'}
            </p>
          </div>
        ) : (
          <p className="mt-2 text-xs leading-relaxed text-neutral-500">Selecione um asset no canvas ou na lista para editar posição, escala, rotação e opacidade neste frame.</p>
        )}
      </section>
    </aside>
  )
}

function NumberField({ label, value, onChange, step = 1, min, max, disabled = false }: { label: string; value: number; onChange: (value: number) => void; step?: number; min?: number; max?: number; disabled?: boolean }) {
  return (
    <label className="flex flex-col gap-1">
      <span className="text-[10px] font-medium uppercase tracking-wide text-neutral-500">{label}</span>
      <input type="number" value={value} step={step} min={min} max={max} disabled={disabled} onChange={(event) => onChange(Number(event.target.value))} className="h-8 w-full rounded-md border border-neutral-700 bg-neutral-800 px-2 text-sm text-neutral-100 outline-none focus:border-amber-400 disabled:cursor-not-allowed disabled:text-neutral-500" />
    </label>
  )
}

function SmallButton({ label, onClick, disabled, children }: { label: string; onClick: () => void; disabled?: boolean; children: React.ReactNode }) {
  return (
    <button type="button" title={label} aria-label={label} onClick={onClick} disabled={disabled} className="flex h-6 w-6 items-center justify-center rounded text-neutral-400 transition-colors hover:bg-neutral-700 hover:text-neutral-100 disabled:cursor-not-allowed disabled:opacity-30">
      {children}
    </button>
  )
}
