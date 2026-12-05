'use client'

import useSWR from 'swr'
import { Film } from 'lucide-react'
import type { Character } from './types'
import { carregarFundos } from '@/lib/pastas-cliente'

type BackgroundPickerProps = {
  character: Character
  onChange: (videoName: string | null) => void
}

/** Escolhe um vídeo .mp4 da pasta fundos/ como fundo da animação. Fica gravado no .sprite só pelo nome. */
export function BackgroundPicker({ character, onChange }: BackgroundPickerProps) {
  const { data, error } = useSWR('pasta-fundos', carregarFundos, { revalidateOnFocus: true, shouldRetryOnError: false })
  const current = character.background.mode === 'video' ? (character.background.videoName ?? '') : ''
  const missing = current !== '' && data !== undefined && !data.some((item) => item.file === current)

  return (
    <div className="flex items-center gap-1.5">
      <Film className="h-4 w-4 text-neutral-500" aria-hidden />
      <span className="text-xs font-medium text-neutral-400">Fundo</span>
      <select
        aria-label="Selecionar fundo em vídeo"
        data-testid="background-select"
        disabled={Boolean(error)}
        title={error ? 'A pasta fundos/ só funciona com o editor aberto pelo INICIAR.bat (ou pnpm dev).' : 'Vídeos .mp4 da pasta fundos/'}
        className="h-8 max-w-44 rounded-md border border-neutral-700 bg-neutral-800 px-2 text-sm text-neutral-100 outline-none focus:border-sky-500 disabled:opacity-50"
        value={current}
        onChange={(event) => onChange(event.target.value || null)}
      >
        <option value="">Sem vídeo</option>
        {missing && <option value={current}>{current} (não encontrado)</option>}
        {data?.map((item) => (
          <option key={item.file} value={item.file}>
            {item.name}
          </option>
        ))}
      </select>
      {data && data.length === 0 && <span className="text-[11px] text-neutral-500">pasta fundos/ vazia</span>}
    </div>
  )
}
