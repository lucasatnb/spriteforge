'use client'

import { useEffect, useState } from 'react'
import { GitBranch, Link2, LockKeyhole, MousePointer2, Unlink, Zap } from 'lucide-react'
import { getRootAssetIds, getWorldTransforms, wouldCreateCycle } from './rig'
import type { Character, Frame, Transform } from './types'

type RigPanelProps = {
  character: Character
  frame: Frame
  selectedAssetId: string | null
  showJoints: boolean
  snapEnabled: boolean
  onSelectAsset: (id: string | null) => void
  onAttachAsset: (childId: string, parentId: string) => void
  onDetachAsset: (childId: string) => void
  onUpdateTransform: (assetId: string, patch: Partial<Transform>) => void
  onToggleJoints: () => void
  onToggleSnap: () => void
}

export function RigPanel({
  character,
  frame,
  selectedAssetId,
  showJoints,
  snapEnabled,
  onSelectAsset,
  onAttachAsset,
  onDetachAsset,
  onUpdateTransform,
  onToggleJoints,
  onToggleSnap,
}: RigPanelProps) {
  const [parentChoice, setParentChoice] = useState('')
  const selectedAsset = character.assets.find((asset) => asset.id === selectedAssetId) ?? null
  const selectedLink = selectedAssetId ? character.rig?.[selectedAssetId] : undefined
  const world = getWorldTransforms(character, frame)
  const selectedWorld = selectedAssetId ? world[selectedAssetId] : undefined
  const selectedRaw = selectedAssetId ? frame.transforms[selectedAssetId] : undefined

  useEffect(() => {
    setParentChoice(selectedLink?.parentId ?? '')
  }, [selectedAssetId, selectedLink?.parentId])

  const parentName = selectedLink
    ? character.assets.find((asset) => asset.id === selectedLink.parentId)?.name
    : null

  function renderHierarchy(assetId: string, depth = 0): React.ReactNode {
    const asset = character.assets.find((candidate) => candidate.id === assetId)
    if (!asset) return null
    const children = character.assets.filter((candidate) => character.rig?.[candidate.id]?.parentId === assetId)
    return (
      <div key={assetId}>
        <button
          type="button"
          onClick={() => onSelectAsset(assetId)}
          className={`flex w-full items-center gap-1.5 rounded px-2 py-1.5 text-left text-[11px] transition-colors ${
            selectedAssetId === assetId ? 'bg-amber-400/15 text-amber-300' : 'text-neutral-400 hover:bg-neutral-800'
          }`}
          style={{ paddingLeft: `${8 + depth * 14}px` }}
        >
          {depth > 0 ? <Link2 className="h-3 w-3 shrink-0 text-sky-500" /> : <GitBranch className="h-3 w-3 shrink-0 text-neutral-600" />}
          <span className="truncate">{asset.name}</span>
        </button>
        {children.map((child) => renderHierarchy(child.id, depth + 1))}
      </div>
    )
  }

  return (
    <aside className="flex w-full shrink-0 flex-col overflow-y-auto border-t border-neutral-800 bg-neutral-900 lg:w-80 lg:border-l lg:border-t-0">
      <section className="border-b border-neutral-800 p-3">
        <div className="flex items-center justify-between">
          <h2 className="text-xs font-semibold uppercase tracking-[0.12em] text-neutral-300">Articulação</h2>
          <span className="rounded bg-sky-400/10 px-1.5 py-0.5 text-[10px] font-medium text-sky-300">Rig 2D</span>
        </div>
        {selectedAsset && selectedRaw && selectedWorld ? (
          <div className="mt-3">
            <p className="truncate text-sm font-semibold text-neutral-100">{selectedAsset.name}</p>
            <p className="mt-1 text-[11px] text-neutral-500">
              {selectedLink ? `Conectada a ${parentName ?? 'peça pai'}` : 'Peça solta · pronta para conectar'}
            </p>
            <div className="mt-3 flex gap-2">
              <select
                aria-label="Peça pai para conexão"
                value={parentChoice}
                onChange={(event) => setParentChoice(event.target.value)}
                className="h-8 min-w-0 flex-1 rounded-md border border-neutral-700 bg-neutral-800 px-2 text-xs text-neutral-200 outline-none focus:border-amber-400"
              >
                <option value="">Escolher peça pai…</option>
                {character.assets.map((asset) => {
                  if (asset.id === selectedAsset.id || wouldCreateCycle(character, selectedAsset.id, asset.id)) return null
                  return <option key={asset.id} value={asset.id}>{asset.name}</option>
                })}
              </select>
              <button
                type="button"
                disabled={!parentChoice || parentChoice === selectedLink?.parentId}
                onClick={() => onAttachAsset(selectedAsset.id, parentChoice)}
                className="flex h-8 items-center gap-1 rounded-md bg-sky-500 px-2.5 text-xs font-semibold text-white transition-colors hover:bg-sky-400 disabled:cursor-not-allowed disabled:opacity-30"
              >
                <Link2 className="h-3.5 w-3.5" aria-hidden />
                Conectar
              </button>
            </div>
            {selectedLink && (
              <button
                type="button"
                onClick={() => onDetachAsset(selectedAsset.id)}
                className="mt-2 flex h-8 w-full items-center justify-center gap-1.5 rounded-md border border-neutral-700 bg-neutral-800 text-xs font-medium text-neutral-300 transition-colors hover:bg-neutral-700"
              >
                <Unlink className="h-3.5 w-3.5" aria-hidden />
                Desconectar de {parentName ?? 'peça pai'}
              </button>
            )}
          </div>
        ) : (
          <p className="mt-3 text-xs leading-relaxed text-neutral-500">
            Selecione uma peça para conectar a outra e criar uma articulação.
          </p>
        )}
      </section>

      <section className="border-b border-neutral-800 p-3">
        <h2 className="text-xs font-semibold uppercase tracking-[0.12em] text-neutral-300">Propriedades</h2>
        {selectedAsset && selectedRaw && selectedWorld ? (
          <div className="mt-3 space-y-2">
            <div className="grid grid-cols-2 gap-2">
              <NumberField label="X" value={Math.round(selectedWorld.x * 10) / 10} disabled={Boolean(selectedLink)} onChange={(value) => onUpdateTransform(selectedAsset.id, { x: value })} />
              <NumberField label="Y" value={Math.round(selectedWorld.y * 10) / 10} disabled={Boolean(selectedLink)} onChange={(value) => onUpdateTransform(selectedAsset.id, { y: value })} />
              <NumberField label="Rotação" value={selectedRaw.rotation} step={1} onChange={(value) => onUpdateTransform(selectedAsset.id, { rotation: value })} />
              <NumberField label="Escala" value={selectedRaw.scaleX} step={0.05} min={0.01} onChange={(value) => onUpdateTransform(selectedAsset.id, { scaleX: value, scaleY: value })} />
            </div>
            {selectedLink && (
              <p className="flex items-start gap-1.5 rounded-md bg-neutral-800/70 p-2 text-[10px] leading-relaxed text-neutral-500">
                <LockKeyhole className="mt-0.5 h-3 w-3 shrink-0 text-sky-400" aria-hidden />
                X e Y são calculados pelo encaixe. Arraste a peça no canvas para girar a articulação.
              </p>
            )}
          </div>
        ) : (
          <p className="mt-2 text-xs text-neutral-500">Nenhuma peça selecionada.</p>
        )}
      </section>

      <section className="border-b border-neutral-800 p-3">
        <div className="flex items-center justify-between">
          <h2 className="text-xs font-semibold uppercase tracking-[0.12em] text-neutral-300">Hierarquia</h2>
          <span className="text-[10px] text-neutral-600">pai → filho</span>
        </div>
        <div className="mt-2 max-h-44 space-y-0.5 overflow-y-auto rounded-md border border-neutral-800 bg-neutral-950/50 p-1">
          {getRootAssetIds(character).map((assetId) => renderHierarchy(assetId))}
        </div>
      </section>

      <section className="space-y-2 p-3">
        <ToggleRow label="Mostrar articulações" checked={showJoints} onChange={onToggleJoints} />
        <ToggleRow label="Encaixe automático ao soltar" checked={snapEnabled} onChange={onToggleSnap} />
        <div className="mt-3 rounded-lg border border-amber-400/15 bg-amber-400/5 p-2.5 text-[10px] leading-relaxed text-neutral-400">
          <p className="flex items-center gap-1.5 font-semibold text-amber-300"><MousePointer2 className="h-3 w-3" />Como montar</p>
          <p className="mt-1.5">1. Posicione uma peça solta.</p>
          <p>2. Solte perto de outra ou use Conectar.</p>
          <p>3. Arraste a peça conectada para testar o movimento.</p>
        </div>
        <p className="flex items-center gap-1.5 text-[10px] text-neutral-600"><Zap className="h-3 w-3" />As conexões valem para todos os movimentos.</p>
      </section>
    </aside>
  )
}

function NumberField({
  label,
  value,
  onChange,
  step = 1,
  min,
  disabled = false,
}: {
  label: string
  value: number
  onChange: (value: number) => void
  step?: number
  min?: number
  disabled?: boolean
}) {
  return (
    <label className="flex flex-col gap-1">
      <span className="text-[10px] font-medium uppercase tracking-wide text-neutral-500">{label}</span>
      <input
        type="number"
        aria-label={label}
        value={value}
        step={step}
        min={min}
        disabled={disabled}
        onChange={(event) => onChange(Number(event.target.value))}
        className="h-8 w-full rounded-md border border-neutral-700 bg-neutral-800 px-2 text-xs text-neutral-100 outline-none focus:border-amber-400 disabled:cursor-not-allowed disabled:text-neutral-500"
      />
    </label>
  )
}

function ToggleRow({ label, checked, onChange }: { label: string; checked: boolean; onChange: () => void }) {
  return (
    <label className="flex cursor-pointer items-center justify-between gap-3 text-xs text-neutral-400">
      <span>{label}</span>
      <input type="checkbox" checked={checked} onChange={onChange} className="h-3.5 w-3.5 accent-amber-400" />
    </label>
  )
}
