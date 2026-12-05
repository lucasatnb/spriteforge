'use client'

import { useState } from 'react'
import useSWR from 'swr'
import { FolderDown, Users } from 'lucide-react'
import { FramePreview } from './frame-preview'
import type { Project } from './types'
import { readSpriteUrl } from '@/lib/browser-sprite'
import { carregarPersonagens, urlDoPersonagem } from '@/lib/pastas-cliente'
import type { SpriteFile } from '@/lib/sprite-format'

type CharacterGalleryProps = {
  project: Project
  activeCharacterId: string
  onSelectCharacter: (id: string) => void
  /** Adiciona o .sprite da pasta ao projeto e o deixa selecionado, sem trocar de aba. */
  onImportSprite: (sprite: SpriteFile) => void
}

/** Faixa com os personagens prontos para usar na animação: os do projeto e os .sprite da pasta personagens/. */
export function CharacterGallery({ project, activeCharacterId, onSelectCharacter, onImportSprite }: CharacterGalleryProps) {
  const { data } = useSWR('pasta-personagens', carregarPersonagens, { revalidateOnFocus: true, shouldRetryOnError: false })
  const [loadingFile, setLoadingFile] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  const projectIds = new Set(project.characters.map((character) => character.id))
  const fromFolder = (data?.sprites ?? []).filter((entry) => !projectIds.has(entry.characterId))

  async function useFromFolder(file: string) {
    setLoadingFile(file)
    setError(null)
    try {
      onImportSprite(await readSpriteUrl(urlDoPersonagem(file)))
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : `Não foi possível abrir ${file}.`)
    } finally {
      setLoadingFile(null)
    }
  }

  return (
    <div className="flex items-center gap-3 border-t border-neutral-800 bg-neutral-900/80 px-3 py-2" data-testid="character-gallery">
      <span className="flex shrink-0 items-center gap-1.5 text-xs font-medium text-neutral-400">
        <Users className="h-4 w-4 text-neutral-500" aria-hidden />
        Personagens
      </span>
      <ul className="flex min-w-0 flex-1 gap-2 overflow-x-auto pb-0.5" aria-label="Personagens disponíveis">
        {project.characters.map((character) => {
          const active = character.id === activeCharacterId
          const frame = character.animations[0]?.frames[0]
          return (
            <li key={character.id} className="shrink-0">
              <button
                type="button"
                data-testid={`gallery-character-${character.id}`}
                aria-pressed={active}
                title={`Usar ${character.name}`}
                onClick={() => onSelectCharacter(character.id)}
                className={`flex items-center gap-2 rounded-md border py-1 pl-1 pr-2.5 text-left transition-colors ${
                  active ? 'border-amber-400 bg-amber-400/10' : 'border-neutral-700 bg-neutral-800 hover:border-neutral-500'
                }`}
              >
                <span className="flex h-11 w-9 items-center justify-center">
                  {frame ? <FramePreview character={character} frame={frame} size={42} /> : null}
                </span>
                <span className="max-w-28 truncate text-xs font-medium text-neutral-100">{character.name}</span>
              </button>
            </li>
          )
        })}
        {fromFolder.map((entry) => (
          <li key={entry.file} className="shrink-0">
            <button
              type="button"
              data-testid={`gallery-folder-${entry.file}`}
              disabled={loadingFile !== null}
              title={`Adicionar ${entry.name} (pasta personagens/) e usar`}
              onClick={() => void useFromFolder(entry.file)}
              className="flex h-[3.25rem] items-center gap-2 rounded-md border border-dashed border-neutral-600 px-2.5 text-left text-xs text-neutral-300 transition-colors hover:border-amber-400 hover:text-amber-200 disabled:opacity-50"
            >
              <FolderDown className="h-4 w-4 shrink-0" aria-hidden />
              <span className="max-w-28 truncate">{loadingFile === entry.file ? 'Abrindo…' : entry.name}</span>
            </button>
          </li>
        ))}
      </ul>
      {error && <span className="shrink-0 text-[11px] text-red-400" role="alert">{error}</span>}
    </div>
  )
}
