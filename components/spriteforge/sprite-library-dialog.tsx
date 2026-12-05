'use client'

import { useRef, useState } from 'react'
import useSWR from 'swr'
import { FileUp, LibraryBig, PackagePlus, RefreshCw, Workflow } from 'lucide-react'

import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { readSpriteUrl } from '@/lib/browser-sprite'
import { carregarPersonagens, urlDoPersonagem, type ListaDePersonagens } from '@/lib/pastas-cliente'
import type { SpriteFile } from '@/lib/sprite-format'

type SpriteLibraryDialogProps = {
  open: boolean
  currentCharacterName: string
  onOpenChange: (open: boolean) => void
  onImportSprite: (sprite: SpriteFile) => void | Promise<void>
  onImportFile: (file: File) => void | Promise<void>
  onApplyAnimations: (sprite: SpriteFile) => void | Promise<void>
}

export function SpriteLibraryDialog({
  open,
  currentCharacterName,
  onOpenChange,
  onImportSprite,
  onImportFile,
  onApplyAnimations,
}: SpriteLibraryDialogProps) {
  const fileInputRef = useRef<HTMLInputElement>(null)
  const [pendingAction, setPendingAction] = useState<string | null>(null)
  const [actionError, setActionError] = useState<string | null>(null)
  const { data, error, isLoading, mutate } = useSWR<ListaDePersonagens>(open ? 'pasta-personagens' : null, carregarPersonagens)

  async function runAction(key: string, action: () => void | Promise<void>) {
    setPendingAction(key)
    setActionError(null)
    try {
      await action()
      onOpenChange(false)
    } catch (cause) {
      setActionError(cause instanceof Error ? cause.message : 'Não foi possível concluir a ação.')
    } finally {
      setPendingAction(null)
    }
  }

  function useSprite(entryFile: string, action: 'import' | 'apply') {
    return runAction(`${action}:${entryFile}`, async () => {
      const sprite = await readSpriteUrl(urlDoPersonagem(entryFile))
      if (action === 'import') await onImportSprite(sprite)
      else await onApplyAnimations(sprite)
    })
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent
        data-testid="sprite-library-dialog"
        className="dark max-h-[85dvh] grid-rows-[auto_minmax(0,1fr)_auto] overflow-hidden sm:max-w-2xl"
      >
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2 pr-8">
            <LibraryBig className="size-4 text-amber-400" aria-hidden />
            Biblioteca .sprite
          </DialogTitle>
          <DialogDescription>
            Adicione um personagem completo ou reaproveite as animações em {currentCharacterName}. Os vínculos das peças fazem a adaptação para o novo rig.
          </DialogDescription>
        </DialogHeader>

        <div className="min-h-0 overflow-y-auto pr-1">
          {isLoading && <p className="py-8 text-center text-sm text-muted-foreground" role="status">Carregando biblioteca…</p>}
          {error && <p className="rounded-lg border border-destructive/30 bg-destructive/10 p-3 text-sm text-destructive" role="alert">{error.message}</p>}
          {actionError && <p className="mb-3 rounded-lg border border-destructive/30 bg-destructive/10 p-3 text-sm text-destructive" role="alert">{actionError}</p>}
          {data?.sprites.length === 0 && (
            <div className="rounded-lg border border-dashed p-6 text-center">
              <p className="font-medium">Nenhum personagem instalado</p>
              <p className="mt-1 text-sm text-muted-foreground">Salve um personagem pela aba Personagens, importe um arquivo abaixo ou copie um .sprite para a pasta personagens/.</p>
            </div>
          )}
          <div className="flex flex-col gap-3">
            {data?.sprites.map((entry) => {
              const importing = pendingAction === `import:${entry.file}`
              const applying = pendingAction === `apply:${entry.file}`
              return (
                <article key={entry.file} className="rounded-lg border bg-card p-3">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <h3 className="text-sm font-semibold text-card-foreground">{entry.name}</h3>
                      <p className="mt-1 text-xs text-muted-foreground">
                        {entry.file} · {entry.assetCount} peças · {entry.bindings.length} vínculos
                      </p>
                    </div>
                    <span className="rounded-md bg-secondary px-2 py-1 text-[11px] text-secondary-foreground">
                      {entry.animations.length} animações
                    </span>
                  </div>
                  <p className="mt-3 text-xs leading-relaxed text-muted-foreground">
                    {entry.animations.map((animation) => `${animation.name} (${animation.frames} frames)`).join(' · ')}
                  </p>
                  <div className="mt-3 flex flex-wrap gap-2">
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      data-testid={`import-sprite-${entry.file}`}
                      disabled={pendingAction !== null}
                      onClick={() => useSprite(entry.file, 'import')}
                    >
                      <PackagePlus data-icon="inline-start" aria-hidden />
                      {importing ? 'Adicionando…' : 'Adicionar personagem'}
                    </Button>
                    <Button
                      type="button"
                      size="sm"
                      data-testid={`apply-sprite-${entry.file}`}
                      disabled={pendingAction !== null}
                      onClick={() => useSprite(entry.file, 'apply')}
                    >
                      <Workflow data-icon="inline-start" aria-hidden />
                      {applying ? 'Aplicando…' : 'Aplicar animações'}
                    </Button>
                  </div>
                </article>
              )
            })}
          </div>
        </div>

        <DialogFooter className="items-center sm:justify-between">
          <div className="text-xs text-muted-foreground">
            <p>Para instalar um arquivo exportado:</p>
            <code className="mt-1 block rounded bg-muted px-1.5 py-1 text-[11px]">pnpm sprite add personagem.sprite</code>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button type="button" variant="ghost" size="sm" onClick={() => mutate()} disabled={pendingAction !== null}>
              <RefreshCw data-icon="inline-start" aria-hidden />
              Atualizar
            </Button>
            <Button type="button" variant="outline" size="sm" onClick={() => fileInputRef.current?.click()} disabled={pendingAction !== null}>
              <FileUp data-icon="inline-start" aria-hidden />
              Importar .sprite
            </Button>
          </div>
          <input
            ref={fileInputRef}
            type="file"
            accept=".sprite,application/json"
            className="hidden"
            onChange={(event) => {
              const file = event.target.files?.[0]
              if (file) void runAction(`file:${file.name}`, () => onImportFile(file))
              event.target.value = ''
            }}
          />
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
