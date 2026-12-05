'use client'

import { Copy, Pencil, Plus, Trash2, User, Activity } from 'lucide-react'
import type { Project } from './types'
import { BackgroundPicker } from './background-picker'

type CharacterBarProps = {
  project: Project
  activeCharacterId: string
  activeAnimationId: string
  onSelectCharacter: (id: string) => void
  onSelectAnimation: (id: string) => void
  onAddCharacter: () => void
  onDuplicateCharacter: () => void
  onRenameCharacter: () => void
  onDeleteCharacter: () => void
  onAddAnimation: () => void
  onRenameAnimation: () => void
  onDeleteAnimation: () => void
  onChangeBackgroundVideo?: (videoName: string | null) => void
}

export function CharacterBar({
  project,
  activeCharacterId,
  activeAnimationId,
  onSelectCharacter,
  onSelectAnimation,
  onAddCharacter,
  onDuplicateCharacter,
  onRenameCharacter,
  onDeleteCharacter,
  onAddAnimation,
  onRenameAnimation,
  onDeleteAnimation,
  onChangeBackgroundVideo,
}: CharacterBarProps) {
  const character = project.characters.find((c) => c.id === activeCharacterId)
  const canDeleteCharacter = project.characters.length > 1
  const canDeleteAnimation = (character?.animations.length ?? 0) > 1

  return (
    <div className="flex flex-wrap items-center gap-2 border-t border-neutral-800 bg-neutral-900 px-3 py-2">
      <div className="flex items-center gap-1.5">
        <User className="h-4 w-4 text-neutral-500" aria-hidden />
        <span className="text-xs font-medium text-neutral-400">Personagem</span>
        <select
          aria-label="Selecionar personagem"
          className="h-8 rounded-md border border-neutral-700 bg-neutral-800 px-2 text-sm text-neutral-100 outline-none focus:border-sky-500"
          value={activeCharacterId}
          onChange={(e) => onSelectCharacter(e.target.value)}
        >
          {project.characters.map((c) => (
            <option key={c.id} value={c.id}>
              {c.name}
            </option>
          ))}
        </select>
        <IconButton label="Novo personagem" onClick={onAddCharacter}>
          <Plus className="h-4 w-4" />
        </IconButton>
        <IconButton label="Duplicar personagem" onClick={onDuplicateCharacter}>
          <Copy className="h-4 w-4" />
        </IconButton>
        <IconButton label="Renomear personagem" onClick={onRenameCharacter}>
          <Pencil className="h-4 w-4" />
        </IconButton>
        <IconButton label="Excluir personagem" onClick={onDeleteCharacter} disabled={!canDeleteCharacter}>
          <Trash2 className="h-4 w-4" />
        </IconButton>
      </div>

      <div className="mx-1 h-5 w-px bg-neutral-700" aria-hidden />

      <div className="flex items-center gap-1.5">
        <Activity className="h-4 w-4 text-neutral-500" aria-hidden />
        <span className="text-xs font-medium text-neutral-400">Movimento</span>
        <select
          aria-label="Selecionar movimento"
          className="h-8 rounded-md border border-neutral-700 bg-neutral-800 px-2 text-sm text-neutral-100 outline-none focus:border-sky-500"
          value={activeAnimationId}
          onChange={(e) => onSelectAnimation(e.target.value)}
        >
          {character?.animations.map((a) => (
            <option key={a.id} value={a.id}>
              {a.name}
            </option>
          ))}
        </select>
        <IconButton label="Novo movimento" onClick={onAddAnimation}>
          <Plus className="h-4 w-4" />
        </IconButton>
        <IconButton label="Renomear movimento" onClick={onRenameAnimation}>
          <Pencil className="h-4 w-4" />
        </IconButton>
        <IconButton label="Excluir movimento" onClick={onDeleteAnimation} disabled={!canDeleteAnimation}>
          <Trash2 className="h-4 w-4" />
        </IconButton>
      </div>

      {character && onChangeBackgroundVideo && (
        <>
          <div className="mx-1 h-5 w-px bg-neutral-700" aria-hidden />
          <BackgroundPicker character={character} onChange={onChangeBackgroundVideo} />
        </>
      )}
    </div>
  )
}

function IconButton({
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
      className="flex h-7 w-7 items-center justify-center rounded-md text-neutral-400 transition-colors hover:bg-neutral-800 hover:text-neutral-100 disabled:cursor-not-allowed disabled:opacity-40"
    >
      {children}
    </button>
  )
}
