'use client'

import { useRef } from 'react'
import { Clapperboard, FileDown, FolderOpen, Layers3, LibraryBig, Save, Users, Workflow } from 'lucide-react'
import type { WorkspaceMode } from './types'

type WorkspaceHeaderProps = {
  mode: WorkspaceMode
  connectionCount: number
  onModeChange: (mode: WorkspaceMode) => void
  exportingSprite: boolean
  onSaveProject: () => void
  onOpenProject: (file: File) => void
  onExportSprite: () => void
  onOpenLibrary: () => void
}

export function WorkspaceHeader({
  mode,
  connectionCount,
  onModeChange,
  exportingSprite,
  onSaveProject,
  onOpenProject,
  onExportSprite,
  onOpenLibrary,
}: WorkspaceHeaderProps) {
  const openInputRef = useRef<HTMLInputElement>(null)

  return (
    <header className="flex min-h-14 flex-wrap items-center gap-3 border-b border-neutral-800 bg-neutral-950 px-3 py-2 sm:px-4">
      <div className="flex items-center gap-2.5">
        <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-amber-400 text-neutral-950">
          <Layers3 className="h-4 w-4" aria-hidden />
        </div>
        <div className="leading-none">
          <h1 className="text-sm font-bold tracking-tight text-neutral-100">
            Sprite<span className="text-amber-400">Forge</span>
          </h1>
          <p className="mt-1 text-[10px] uppercase tracking-[0.16em] text-neutral-500">Studio de personagens</p>
        </div>
      </div>

      <nav aria-label="Etapas do editor" className="flex items-center gap-1 rounded-lg border border-neutral-800 bg-neutral-900 p-1">
        <button
          type="button"
          data-testid="characters-step"
          aria-pressed={mode === 'characters'}
          onClick={() => onModeChange('characters')}
          className={`flex h-8 items-center gap-2 rounded-md px-2.5 text-xs font-semibold transition-colors sm:px-3 ${
            mode === 'characters' ? 'bg-neutral-700 text-white' : 'text-neutral-500 hover:text-neutral-200'
          }`}
        >
          <Users className="h-3.5 w-3.5" aria-hidden />
          <span><span className="mr-1.5 text-[10px] text-neutral-500">01</span>Personagens</span>
        </button>
        <button
          type="button"
          data-testid="assembly-step"
          aria-pressed={mode === 'assembly'}
          onClick={() => onModeChange('assembly')}
          className={`flex h-8 items-center gap-2 rounded-md px-2.5 text-xs font-semibold transition-colors sm:px-3 ${
            mode === 'assembly' ? 'bg-neutral-700 text-white' : 'text-neutral-500 hover:text-neutral-200'
          }`}
        >
          <Workflow className="h-3.5 w-3.5" aria-hidden />
          <span><span className="mr-1.5 text-[10px] text-neutral-500">02</span>Montagem</span>
        </button>
        <button
          type="button"
          data-testid="animation-step"
          aria-pressed={mode === 'animation'}
          onClick={() => onModeChange('animation')}
          className={`flex h-8 items-center gap-2 rounded-md px-2.5 text-xs font-semibold transition-colors sm:px-3 ${
            mode === 'animation' ? 'bg-neutral-700 text-white' : 'text-neutral-500 hover:text-neutral-200'
          }`}
        >
          <Clapperboard className="h-3.5 w-3.5" aria-hidden />
          <span><span className="mr-1.5 text-[10px] text-neutral-500">03</span>Animação</span>
        </button>
      </nav>

      <div className="ml-auto flex items-center gap-1.5">
        <span className="mr-1 hidden items-center gap-1.5 text-[11px] text-neutral-500 md:flex">
          <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
          {connectionCount} articulações ativas
        </span>
        <button
          type="button"
          data-testid="open-sprite-library"
          aria-label="Abrir biblioteca .sprite"
          onClick={onOpenLibrary}
          title="Biblioteca de personagens e animações .sprite"
          className="flex h-8 items-center gap-1.5 rounded-md border border-amber-400/40 bg-amber-400/10 px-2.5 text-xs font-medium text-amber-300 transition-colors hover:bg-amber-400/20"
        >
          <LibraryBig className="h-3.5 w-3.5" aria-hidden />
          <span className="hidden sm:inline">Biblioteca</span>
        </button>
        <button
          type="button"
          data-testid="export-sprite"
          aria-label="Exportar personagem como .sprite"
          onClick={onExportSprite}
          disabled={exportingSprite}
          title="Exportar personagem e animações em um arquivo .sprite"
          className="flex h-8 items-center gap-1.5 rounded-md border border-neutral-700 bg-neutral-900 px-2.5 text-xs font-medium text-neutral-200 transition-colors hover:bg-neutral-800 disabled:opacity-50"
        >
          <FileDown className="h-3.5 w-3.5" aria-hidden />
          <span className="hidden sm:inline">{exportingSprite ? 'Gerando…' : '.sprite'}</span>
        </button>
        <button
          type="button"
          aria-label="Salvar projeto"
          onClick={onSaveProject}
          title="Salvar projeto em JSON (Ctrl+S)"
          className="flex h-8 items-center gap-1.5 rounded-md border border-neutral-700 bg-neutral-900 px-2.5 text-xs font-medium text-neutral-200 transition-colors hover:bg-neutral-800"
        >
          <Save className="h-3.5 w-3.5" aria-hidden />
          <span className="hidden sm:inline">Salvar</span>
        </button>
        <button
          type="button"
          aria-label="Abrir projeto"
          onClick={() => openInputRef.current?.click()}
          className="flex h-8 items-center gap-1.5 rounded-md border border-neutral-700 bg-neutral-900 px-2.5 text-xs font-medium text-neutral-200 transition-colors hover:bg-neutral-800"
        >
          <FolderOpen className="h-3.5 w-3.5" aria-hidden />
          <span className="hidden sm:inline">Abrir</span>
        </button>
        <input
          ref={openInputRef}
          type="file"
          accept=".json,application/json"
          className="hidden"
          onChange={(event) => {
            const file = event.target.files?.[0]
            if (file) onOpenProject(file)
            event.target.value = ''
          }}
        />
      </div>
    </header>
  )
}
