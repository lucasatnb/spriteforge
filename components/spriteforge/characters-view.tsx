'use client'

import { useRef, useState } from 'react'
import useSWR from 'swr'
import {
  Clapperboard,
  Copy,
  FolderDown,
  FolderUp,
  ImagePlus,
  Pencil,
  Plus,
  RefreshCw,
  Trash2,
  Upload,
  Workflow,
  X,
} from 'lucide-react'
import { FramePreview } from './frame-preview'
import { countRigLinks } from './rig'
import { MAX_ASSET_IMAGES, getAssetImages } from './utils'
import type { Character, Project } from './types'
import { makePortableSprite, readSpriteUrl } from '@/lib/browser-sprite'
import {
  apagarPersonagem,
  carregarPersonagens,
  gravarPersonagem,
  urlDoPersonagem,
} from '@/lib/pastas-cliente'
import { serializeSpriteFile, type SpriteFile } from '@/lib/sprite-format'

type CharactersViewProps = {
  project: Project
  activeCharacterId: string
  onSelectCharacter: (id: string) => void
  onUseInAnimation: (id: string) => void
  onEditAssembly: (id: string) => void
  onAddCharacter: () => void
  onDuplicateCharacter: () => void
  onRenameCharacter: () => void
  onDeleteCharacter: () => void
  onAddVariants: (assetId: string, files: FileList) => void
  onRemoveVariant: (assetId: string, index: number) => void
  /** Põe o .sprite no projeto sem sair da aba. */
  onImportSprite: (sprite: SpriteFile) => void
  onImportSpriteFile: (file: File) => Promise<void>
}

type Aviso = { tipo: 'ok' | 'erro'; texto: string }

function countImages(character: Character) {
  return character.assets.reduce((total, asset) => total + getAssetImages(asset).length, 0)
}

export function CharactersView({
  project,
  activeCharacterId,
  onSelectCharacter,
  onUseInAnimation,
  onEditAssembly,
  onAddCharacter,
  onDuplicateCharacter,
  onRenameCharacter,
  onDeleteCharacter,
  onAddVariants,
  onRemoveVariant,
  onImportSprite,
  onImportSpriteFile,
}: CharactersViewProps) {
  const character = project.characters.find((item) => item.id === activeCharacterId) ?? project.characters[0]
  const variantInputRef = useRef<HTMLInputElement>(null)
  const variantTargetRef = useRef<string | null>(null)
  const importInputRef = useRef<HTMLInputElement>(null)
  const [aviso, setAviso] = useState<Aviso | null>(null)
  const [ocupado, setOcupado] = useState<string | null>(null)
  const { data, error, isLoading, mutate } = useSWR('pasta-personagens', carregarPersonagens, { revalidateOnFocus: true })

  const referenceFrame = character.animations[0]?.frames[0]

  async function executar(chave: string, acao: () => Promise<string | void>) {
    setOcupado(chave)
    setAviso(null)
    try {
      const texto = await acao()
      if (texto) setAviso({ tipo: 'ok', texto })
    } catch (cause) {
      setAviso({ tipo: 'erro', texto: cause instanceof Error ? cause.message : 'Não foi possível concluir a ação.' })
    } finally {
      setOcupado(null)
    }
  }

  function salvarNaPasta(alvo: Character) {
    return executar('salvar', async () => {
      const texto = serializeSpriteFile(await makePortableSprite(alvo))
      let arquivo: string
      try {
        arquivo = await gravarPersonagem(texto)
      } catch (cause) {
        if ((cause as { status?: number }).status !== 409) throw cause
        if (!window.confirm(`${(cause as Error).message}\n\nSubstituir o arquivo existente?`)) return
        arquivo = await gravarPersonagem(texto, { sobrescrever: true })
      }
      await mutate()
      return `${alvo.name} salvo em personagens/${arquivo}.`
    })
  }

  function adicionarDaPasta(arquivo: string) {
    return executar(`usar:${arquivo}`, async () => {
      onImportSprite(await readSpriteUrl(urlDoPersonagem(arquivo)))
      return `${arquivo} adicionado ao projeto.`
    })
  }

  function excluirDaPasta(arquivo: string) {
    if (!window.confirm(`Excluir ${arquivo} da pasta personagens/? Os personagens já adicionados ao projeto não são afetados.`)) return
    return executar(`excluir:${arquivo}`, async () => {
      await apagarPersonagem(arquivo)
      await mutate()
      return `${arquivo} excluído da pasta.`
    })
  }

  const idsNoProjeto = new Set(project.characters.map((item) => item.id))

  return (
    <div className="flex min-h-0 flex-1 flex-col overflow-y-auto lg:flex-row lg:overflow-hidden" data-testid="characters-view">
      <section
        aria-label="Personagens"
        className="flex w-full shrink-0 flex-col gap-4 border-b border-neutral-800 bg-neutral-900/60 p-4 lg:w-[26rem] lg:overflow-y-auto lg:border-b-0 lg:border-r"
      >
        <div className="flex items-center justify-between gap-2">
          <div>
            <h2 className="text-sm font-semibold text-neutral-100">Personagens do projeto</h2>
            <p className="text-[11px] text-neutral-500">{project.characters.length} disponíveis na aba Animação</p>
          </div>
          <div className="flex items-center gap-1.5">
            <button type="button" onClick={() => importInputRef.current?.click()} className={botao}>
              <Upload className="h-3.5 w-3.5" aria-hidden />
              <span>Importar</span>
            </button>
            <button type="button" data-testid="new-character" onClick={onAddCharacter} className={botaoDestaque}>
              <Plus className="h-3.5 w-3.5" aria-hidden />
              <span>Novo</span>
            </button>
            <input
              ref={importInputRef}
              type="file"
              accept=".sprite,application/json"
              className="hidden"
              onChange={(event) => {
                const file = event.target.files?.[0]
                if (file) void executar('importar', async () => {
                  await onImportSpriteFile(file)
                  return `${file.name} adicionado ao projeto.`
                })
                event.target.value = ''
              }}
            />
          </div>
        </div>

        <ul className="grid grid-cols-2 gap-2.5" aria-label="Lista de personagens">
          {project.characters.map((item) => {
            const active = item.id === character.id
            const first = item.animations[0]?.frames[0]
            return (
              <li key={item.id}>
                <button
                  type="button"
                  data-testid={`character-card-${item.id}`}
                  aria-pressed={active}
                  onClick={() => onSelectCharacter(item.id)}
                  className={`flex w-full flex-col items-center gap-2 rounded-lg border p-2.5 text-left transition-colors ${
                    active ? 'border-amber-400 bg-amber-400/10' : 'border-neutral-800 bg-neutral-900 hover:border-neutral-600'
                  }`}
                >
                  <div className="flex h-28 w-full items-center justify-center">
                    {first ? <FramePreview character={item} frame={first} size={108} /> : null}
                  </div>
                  <div className="w-full">
                    <p className="truncate text-xs font-semibold text-neutral-100">{item.name}</p>
                    <p className="text-[10px] text-neutral-500">
                      {item.assets.length} peças · {item.animations.length} movimentos
                    </p>
                  </div>
                </button>
              </li>
            )
          })}
        </ul>

        <div className="border-t border-neutral-800 pt-4">
          <div className="flex items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-semibold text-neutral-100">Pasta personagens/</h2>
              <p className="text-[11px] text-neutral-500">Arquivos .sprite guardados no disco</p>
            </div>
            <button type="button" aria-label="Atualizar lista da pasta" title="Atualizar" onClick={() => void mutate()} className={botaoIcone}>
              <RefreshCw className={`h-3.5 w-3.5 ${isLoading ? 'animate-spin' : ''}`} aria-hidden />
            </button>
          </div>

          {error && (
            <p className="mt-3 rounded-md border border-neutral-700 bg-neutral-900 p-2.5 text-[11px] leading-relaxed text-neutral-400" role="status">
              {error.message} Você ainda pode usar <strong className="text-neutral-200">Importar</strong> e <strong className="text-neutral-200">.sprite</strong> (baixar) normalmente.
            </p>
          )}
          {data && data.sprites.length === 0 && !data.erros.length && (
            <p className="mt-3 rounded-md border border-dashed border-neutral-700 p-3 text-center text-[11px] text-neutral-500">
              Nenhum .sprite na pasta. Use “Salvar na pasta” no personagem ao lado.
            </p>
          )}
          <ul className="mt-3 flex flex-col gap-2">
            {data?.sprites.map((entry) => {
              const noProjeto = idsNoProjeto.has(entry.characterId)
              return (
                <li key={entry.file} className="rounded-lg border border-neutral-800 bg-neutral-900 p-2.5" data-testid={`folder-sprite-${entry.file}`}>
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <p className="truncate text-xs font-semibold text-neutral-100">{entry.name}</p>
                      <p className="truncate text-[10px] text-neutral-500">
                        {entry.file} · {entry.assetCount} peças · {entry.imagens} imagens · {entry.animations.length} movimentos
                      </p>
                    </div>
                    {noProjeto && <span className="shrink-0 rounded bg-emerald-400/10 px-1.5 py-0.5 text-[10px] font-medium text-emerald-300">no projeto</span>}
                  </div>
                  <div className="mt-2 flex items-center gap-1.5">
                    <button
                      type="button"
                      disabled={ocupado !== null}
                      onClick={() => void adicionarDaPasta(entry.file)}
                      className={botao}
                    >
                      <FolderDown className="h-3.5 w-3.5" aria-hidden />
                      <span>{ocupado === `usar:${entry.file}` ? 'Adicionando…' : noProjeto ? 'Adicionar cópia' : 'Adicionar ao projeto'}</span>
                    </button>
                    <button
                      type="button"
                      aria-label={`Excluir ${entry.file} da pasta`}
                      title="Excluir da pasta"
                      disabled={ocupado !== null}
                      onClick={() => void excluirDaPasta(entry.file)}
                      className={botaoIcone}
                    >
                      <Trash2 className="h-3.5 w-3.5" aria-hidden />
                    </button>
                  </div>
                </li>
              )
            })}
            {data?.erros.map((item) => (
              <li key={item.file} className="rounded-lg border border-red-500/30 bg-red-500/5 p-2.5 text-[11px] text-red-300">
                <strong>{item.file}</strong>: {item.mensagem}
              </li>
            ))}
          </ul>
        </div>
      </section>

      <section aria-label={`Detalhes de ${character.name}`} className="min-w-0 flex-1 p-4 lg:overflow-y-auto lg:p-6">
        {aviso && (
          <p
            role={aviso.tipo === 'erro' ? 'alert' : 'status'}
            className={`mb-4 rounded-md border p-2.5 text-xs ${
              aviso.tipo === 'erro' ? 'border-red-500/30 bg-red-500/10 text-red-300' : 'border-emerald-500/30 bg-emerald-500/10 text-emerald-300'
            }`}
          >
            {aviso.texto}
          </p>
        )}

        <div className="flex flex-wrap items-start gap-5">
          <div className="flex h-48 w-48 shrink-0 items-center justify-center rounded-lg border border-neutral-800 bg-neutral-900">
            {referenceFrame ? <FramePreview character={character} frame={referenceFrame} size={176} /> : null}
          </div>
          <div className="min-w-0 flex-1">
            <h2 className="truncate text-lg font-bold text-neutral-100" data-testid="character-title">{character.name}</h2>
            <p className="mt-1 text-xs text-neutral-500">
              {character.assets.length} peças · {countImages(character)} imagens · {countRigLinks(character)} articulações ·{' '}
              {character.animations.map((animation) => animation.name).join(', ') || 'sem movimentos'}
            </p>
            <div className="mt-4 flex flex-wrap gap-2">
              <button type="button" data-testid="use-in-animation" onClick={() => onUseInAnimation(character.id)} className={botaoDestaque}>
                <Clapperboard className="h-3.5 w-3.5" aria-hidden />
                <span>Usar na animação</span>
              </button>
              <button type="button" onClick={() => onEditAssembly(character.id)} className={botao}>
                <Workflow className="h-3.5 w-3.5" aria-hidden />
                <span>Editar montagem</span>
              </button>
              <button type="button" data-testid="save-to-folder" disabled={ocupado !== null} onClick={() => void salvarNaPasta(character)} className={botao}>
                <FolderUp className="h-3.5 w-3.5" aria-hidden />
                <span>{ocupado === 'salvar' ? 'Salvando…' : 'Salvar na pasta'}</span>
              </button>
              <button type="button" onClick={onDuplicateCharacter} className={botao}>
                <Copy className="h-3.5 w-3.5" aria-hidden />
                <span>Duplicar</span>
              </button>
              <button type="button" onClick={onRenameCharacter} className={botao}>
                <Pencil className="h-3.5 w-3.5" aria-hidden />
                <span>Renomear</span>
              </button>
              <button type="button" disabled={project.characters.length <= 1} onClick={onDeleteCharacter} className={botao}>
                <Trash2 className="h-3.5 w-3.5" aria-hidden />
                <span>Excluir</span>
              </button>
            </div>
          </div>
        </div>

        <div className="mt-7">
          <h3 className="text-sm font-semibold text-neutral-100">Peças e imagens</h3>
          <p className="mt-1 max-w-2xl text-xs leading-relaxed text-neutral-500">
            Cada peça pode ter várias imagens (até {MAX_ASSET_IMAGES}): por exemplo, um monte de braços diferentes. Todas usam o mesmo encaixe e
            você escolhe qual aparece em cada frame, na aba Animação.
          </p>
          <input
            ref={variantInputRef}
            type="file"
            accept="image/*"
            multiple
            className="hidden"
            data-testid="part-variant-input"
            onChange={(event) => {
              const assetId = variantTargetRef.current
              if (assetId && event.target.files?.length) onAddVariants(assetId, event.target.files)
              event.target.value = ''
            }}
          />
          {character.assets.length === 0 ? (
            <p className="mt-3 rounded-md border border-dashed border-neutral-700 p-4 text-center text-xs text-neutral-500">
              Este personagem ainda não tem peças. Abra “Editar montagem” para importar as imagens.
            </p>
          ) : (
            <ul className="mt-3 flex flex-col gap-2">
              {character.assets.map((asset) => {
                const images = getAssetImages(asset)
                const cheio = images.length >= MAX_ASSET_IMAGES
                return (
                  <li key={asset.id} className="rounded-lg border border-neutral-800 bg-neutral-900 p-2.5" data-testid={`part-${asset.id}`}>
                    <div className="flex items-center justify-between gap-2">
                      <p className="min-w-0 truncate text-xs font-semibold text-neutral-100">
                        {asset.name} <span className="font-normal text-neutral-500">· {images.length}/{MAX_ASSET_IMAGES} imagens</span>
                      </p>
                      <button
                        type="button"
                        data-testid={`add-images-${asset.id}`}
                        disabled={cheio}
                        onClick={() => {
                          variantTargetRef.current = asset.id
                          variantInputRef.current?.click()
                        }}
                        className={botao}
                      >
                        <ImagePlus className="h-3.5 w-3.5" aria-hidden />
                        <span>Adicionar imagens</span>
                      </button>
                    </div>
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      {images.map((image, index) => (
                        <div key={`${index}-${image.src.length}`} className="group relative">
                          <div
                            title={`Imagem ${index + 1}${index === 0 ? ' (principal)' : ''}`}
                            className="flex h-14 w-14 items-center justify-center overflow-hidden rounded border border-neutral-700 bg-neutral-800 p-0.5"
                          >
                            <img src={image.src} alt={`${asset.name} ${index + 1}`} draggable={false} className="max-h-full max-w-full object-contain" />
                          </div>
                          <span className="absolute left-0.5 top-0 text-[9px] font-semibold text-neutral-400">{index + 1}</span>
                          {index > 0 && (
                            <button
                              type="button"
                              aria-label={`Remover imagem ${index + 1} de ${asset.name}`}
                              title="Remover imagem"
                              onClick={() => onRemoveVariant(asset.id, index)}
                              className="absolute -right-1 -top-1 hidden h-4 w-4 items-center justify-center rounded-full bg-neutral-700 text-neutral-200 hover:bg-red-500 group-hover:flex focus-visible:flex"
                            >
                              <X className="h-2.5 w-2.5" aria-hidden />
                            </button>
                          )}
                        </div>
                      ))}
                    </div>
                  </li>
                )
              })}
            </ul>
          )}
        </div>
      </section>
    </div>
  )
}

const botao =
  'flex h-8 items-center gap-1.5 rounded-md border border-neutral-700 bg-neutral-900 px-2.5 text-xs font-medium text-neutral-200 transition-colors hover:bg-neutral-800 disabled:cursor-not-allowed disabled:opacity-40'
const botaoDestaque =
  'flex h-8 items-center gap-1.5 rounded-md border border-amber-400/40 bg-amber-400/10 px-2.5 text-xs font-medium text-amber-300 transition-colors hover:bg-amber-400/20 disabled:cursor-not-allowed disabled:opacity-40'
const botaoIcone =
  'flex h-8 w-8 items-center justify-center rounded-md border border-neutral-700 bg-neutral-900 text-neutral-300 transition-colors hover:bg-neutral-800 disabled:cursor-not-allowed disabled:opacity-40'
