'use client'

import { useCallback, useEffect, useRef, useState } from 'react'
import { Toolbar } from './toolbar'
import { CharacterBar } from './character-bar'
import { FrameStrip } from './frame-strip'
import { SpriteCanvas } from './sprite-canvas'
import { AssetPanel } from './asset-panel'
import { AssemblyView } from './assembly-view'
import { CharactersView } from './characters-view'
import { CharacterGallery } from './character-gallery'
import { WorkspaceHeader } from './workspace-header'
import { SpriteLibraryDialog } from './sprite-library-dialog'
import { downloadCharacterSprite, normalizeSpriteCharacter, readSpriteFile } from '@/lib/browser-sprite'
import { drawSpritesheet, getSheetLayout } from '@/lib/render-spritesheet'
import { applySpriteAnimations, createSpriteFile, type SpriteFile } from '@/lib/sprite-format'
import {
  DEFAULT_SCALE,
  MAX_ASSET_IMAGES,
  clamp,
  cloneCharacter,
  cloneFrame,
  createFrame,
  defaultTransform,
  downloadFile,
  getAssetImages,
  loadImage,
  makeDefaultProject,
  normalizeProject,
  uid,
} from './utils'
import {
  attachAsset,
  constrainAssemblyTransform,
  countRigLinks,
  detachAsset,
  getSubtreeBounds,
  getWorldTransforms,
  mapCharacterFrames,
  isBoundsInsideCanvas,
  updateJoint,
} from './rig'
import type {
  Animation,
  Asset,
  AssetVariant,
  Character,
  Frame,
  Point,
  Project,
  Transform,
  WorkspaceMode,
} from './types'

function readFileAsDataURL(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(reader.result as string)
    reader.onerror = reject
    reader.readAsDataURL(file)
  })
}

export function SpriteForgeEditor() {
  const [project, setProject] = useState<Project>(makeDefaultProject)
  const [mode, setMode] = useState<WorkspaceMode>('characters')
  const [activeCharacterId, setActiveCharacterId] = useState('char_cartunesco')
  const [activeAnimationId, setActiveAnimationId] = useState(
    () => project.characters[0].animations[0].id,
  )
  const [activeFrameIndex, setActiveFrameIndex] = useState(0)
  const [selectedAssetId, setSelectedAssetId] = useState<string | null>(null)
  const [playing, setPlaying] = useState(false)
  const [zoom, setZoom] = useState(0.6)
  const [defaultScale, setDefaultScale] = useState(DEFAULT_SCALE)
  const [globalScale, setGlobalScale] = useState(1)
  const viewportRef = useRef<HTMLDivElement>(null)
  const [libraryOpen, setLibraryOpen] = useState(false)
  const [exportingSprite, setExportingSprite] = useState(false)

  const character = project.characters.find((c) => c.id === activeCharacterId) ?? project.characters[0]
  const animation = character.animations.find((a) => a.id === activeAnimationId) ?? character.animations[0]
  const frameIndex = clamp(activeFrameIndex, 0, animation.frames.length - 1)
  const frame = animation.frames[frameIndex]
  const assemblyFrame = character.animations[0]?.frames[0] ?? frame

  const updateCharacter = useCallback(
    (fn: (c: Character) => Character) => {
      setProject((currentProject) => ({
        ...currentProject,
        characters: currentProject.characters.map((c) => (c.id === activeCharacterId ? fn(c) : c)),
      }))
    },
    [activeCharacterId],
  )

  const updateAnimation = useCallback(
    (fn: (a: Animation) => Animation) => {
      updateCharacter((c) => ({
        ...c,
        animations: c.animations.map((a) => (a.id === activeAnimationId ? fn(a) : a)),
      }))
    },
    [updateCharacter, activeAnimationId],
  )

  const updateFrame = useCallback(
    (fn: (f: Frame) => Frame) => {
      updateAnimation((a) => ({
        ...a,
        frames: a.frames.map((f, i) => (i === frameIndex ? fn(f) : f)),
      }))
    },
    [updateAnimation, frameIndex],
  )

  const updateTransform = useCallback(
    (assetId: string, patch: Partial<Transform>) => {
      updateFrame((currentFrame) => ({
        ...currentFrame,
        transforms: {
          ...currentFrame.transforms,
          [assetId]: { ...(currentFrame.transforms[assetId] ?? defaultTransform(defaultScale)), ...patch },
        },
      }))
    },
    [updateFrame, defaultScale],
  )

  /** A pose de montagem é um offset aplicado a todos os frames, preservando o movimento. */
  const updateAssemblyTransform = useCallback(
    (assetId: string, patch: Partial<Transform>) => {
      updateCharacter((currentCharacter) => {
        const referenceFrame = currentCharacter.animations[0]?.frames[0]
        if (!referenceFrame) return currentCharacter
        const constrainedPatch = constrainAssemblyTransform(
          currentCharacter,
          referenceFrame,
          assetId,
          patch,
        )
        const reference = referenceFrame.transforms[assetId] ?? defaultTransform(defaultScale)
        const deltaX = constrainedPatch.x === undefined ? 0 : constrainedPatch.x - reference.x
        const deltaY = constrainedPatch.y === undefined ? 0 : constrainedPatch.y - reference.y
        const deltaRotation = constrainedPatch.rotation === undefined
          ? 0
          : constrainedPatch.rotation - reference.rotation
        const ratioX = constrainedPatch.scaleX === undefined || Math.abs(reference.scaleX) < 0.0001
          ? 1
          : constrainedPatch.scaleX / reference.scaleX
        const ratioY = constrainedPatch.scaleY === undefined || Math.abs(reference.scaleY) < 0.0001
          ? 1
          : constrainedPatch.scaleY / reference.scaleY

        return mapCharacterFrames(currentCharacter, (currentFrame) => {
        const current = currentFrame.transforms[assetId] ?? defaultTransform(defaultScale)
        const next = { ...current }
        if (constrainedPatch.x !== undefined) next.x = current.x + deltaX
        if (constrainedPatch.y !== undefined) next.y = current.y + deltaY
        if (constrainedPatch.rotation !== undefined) next.rotation = current.rotation + deltaRotation
        if (constrainedPatch.scaleX !== undefined) next.scaleX = clamp(current.scaleX * ratioX, 0.0001, 100)
        if (constrainedPatch.scaleY !== undefined) next.scaleY = clamp(current.scaleY * ratioY, 0.0001, 100)
        if (constrainedPatch.opacity !== undefined) next.opacity = constrainedPatch.opacity
        if (constrainedPatch.visible !== undefined) next.visible = constrainedPatch.visible
        if (constrainedPatch.flipX !== undefined) next.flipX = constrainedPatch.flipX
        return {
          ...currentFrame,
          transforms: { ...currentFrame.transforms, [assetId]: next },
        }
        })
      })
    },
    [defaultScale, updateCharacter],
  )

  function changeMode(nextMode: WorkspaceMode) {
    setMode(nextMode)
    setPlaying(false)
    setSelectedAssetId(null)
    setActiveFrameIndex(0)
  }

  function selectCharacter(id: string) {
    const selected = project.characters.find((c) => c.id === id)
    setActiveCharacterId(id)
    setActiveAnimationId(selected?.animations[0]?.id ?? '')
    setActiveFrameIndex(0)
    setSelectedAssetId(null)
    setPlaying(false)
  }

  function selectAnimation(id: string) {
    setActiveAnimationId(id)
    setActiveFrameIndex(0)
    setSelectedAssetId(null)
    setPlaying(false)
  }

  function addCharacter() {
    const name = window.prompt('Nome do personagem:', `Personagem ${project.characters.length + 1}`)
    if (!name) return
    const animationId = uid('anim')
    const newCharacter: Character = {
      id: uid('char'),
      name,
      canvasWidth: 700,
      canvasHeight: 1000,
      background: { mode: 'checker', color: '#171a20', imageSrc: null, showInExport: false },
      assets: [],
      rig: {},
      animations: [{ id: animationId, name: 'Idle', fps: 8, loop: true, frames: [createFrame([])] }],
    }
    setProject((currentProject) => ({ ...currentProject, characters: [...currentProject.characters, newCharacter] }))
    setActiveCharacterId(newCharacter.id)
    setActiveAnimationId(animationId)
    setActiveFrameIndex(0)
    setSelectedAssetId(null)
    setMode('assembly')
  }

  function duplicateCharacter() {
    const copy = cloneCharacter(character)
    setProject((currentProject) => ({ ...currentProject, characters: [...currentProject.characters, copy] }))
    setActiveCharacterId(copy.id)
    setActiveAnimationId(copy.animations[0].id)
    setActiveFrameIndex(0)
    setSelectedAssetId(null)
  }

  function renameCharacter() {
    const name = window.prompt('Nome do personagem:', character.name)
    if (name) updateCharacter((c) => ({ ...c, name }))
  }

  function deleteCharacter() {
    if (project.characters.length <= 1) return
    if (!window.confirm(`Excluir o personagem "${character.name}"?`)) return
    const remaining = project.characters.filter((c) => c.id !== character.id)
    setProject((currentProject) => ({ ...currentProject, characters: remaining }))
    setActiveCharacterId(remaining[0].id)
    setActiveAnimationId(remaining[0].animations[0].id)
    setActiveFrameIndex(0)
    setSelectedAssetId(null)
  }

  function addAnimation() {
    const name = window.prompt('Nome do movimento:', `Movimento ${character.animations.length + 1}`)
    if (!name) return
    const newAnimation: Animation = {
      id: uid('anim'),
      name,
      fps: animation.fps,
      loop: true,
      frames: [cloneFrame(frame)],
    }
    updateCharacter((c) => ({ ...c, animations: [...c.animations, newAnimation] }))
    setActiveAnimationId(newAnimation.id)
    setActiveFrameIndex(0)
  }

  function renameAnimation() {
    const name = window.prompt('Nome do movimento:', animation.name)
    if (name) updateAnimation((a) => ({ ...a, name }))
  }

  function deleteAnimation() {
    if (character.animations.length <= 1) return
    if (!window.confirm(`Excluir o movimento "${animation.name}"?`)) return
    const remaining = character.animations.filter((a) => a.id !== animation.id)
    updateCharacter((c) => ({ ...c, animations: remaining }))
    setActiveAnimationId(remaining[0].id)
    setActiveFrameIndex(0)
  }

  function duplicateFrame(index: number) {
    updateAnimation((a) => {
      const frames = [...a.frames]
      frames.splice(index + 1, 0, cloneFrame(a.frames[index]))
      return { ...a, frames }
    })
    setActiveFrameIndex(index + 1)
    setPlaying(false)
  }

  function addBlankFrame() {
    updateAnimation((a) => ({ ...a, frames: [...a.frames, createFrame(character.assets, defaultScale)] }))
    setActiveFrameIndex(animation.frames.length)
    setPlaying(false)
  }

  function deleteFrame(index: number) {
    if (animation.frames.length <= 1) return
    updateAnimation((a) => ({ ...a, frames: a.frames.filter((_, i) => i !== index) }))
    setActiveFrameIndex((i) => clamp(i >= index ? i - 1 : i, 0, animation.frames.length - 2))
  }

  function moveFrame(index: number, direction: -1 | 1) {
    const target = index + direction
    if (target < 0 || target >= animation.frames.length) return
    updateAnimation((a) => {
      const frames = [...a.frames]
      const [selectedFrame] = frames.splice(index, 1)
      frames.splice(target, 0, selectedFrame)
      return { ...a, frames }
    })
    setActiveFrameIndex(target)
  }

  async function importFiles(files: FileList) {
    for (const file of Array.from(files)) {
      try {
        const src = await readFileAsDataURL(file)
        const image = await loadImage(src)
        const asset: Asset = {
          id: uid('asset'),
          name: file.name.replace(/\.[^.]+$/, ''),
          src,
          width: image.naturalWidth,
          height: image.naturalHeight,
        }
        updateCharacter((c) => {
          const initialScale = Math.min(
            defaultScale,
            c.canvasWidth / asset.width,
            c.canvasHeight / asset.height,
          )
          return mapCharacterFrames({ ...c, assets: [...c.assets, asset] }, (f) => ({
            ...f,
            transforms: {
              ...f.transforms,
              [asset.id]: {
                ...defaultTransform(initialScale),
                x: c.canvasWidth / 2,
                y: c.canvasHeight / 2,
              },
            },
          }))
        })
        setSelectedAssetId(asset.id)
      } catch {
        window.alert(`Não foi possível importar "${file.name}".`)
      }
    }
  }

  async function addVariants(assetId: string, files: FileList) {
    const target = character.assets.find((asset) => asset.id === assetId)
    if (!target) return
    const room = Math.max(0, MAX_ASSET_IMAGES - getAssetImages(target).length)
    const chosen = Array.from(files).slice(0, room)
    if (files.length > chosen.length) {
      window.alert(`Cada asset aceita no máximo ${MAX_ASSET_IMAGES} imagens. ${files.length - chosen.length} arquivo(s) ficaram de fora.`)
    }
    const added: AssetVariant[] = []
    for (const file of chosen) {
      try {
        const src = await readFileAsDataURL(file)
        const image = await loadImage(src)
        added.push({ id: uid('var'), name: file.name.replace(/\.[^.]+$/, ''), src, width: image.naturalWidth, height: image.naturalHeight })
      } catch {
        window.alert(`Não foi possível importar "${file.name}".`)
      }
    }
    if (!added.length) return
    updateCharacter((c) => ({
      ...c,
      assets: c.assets.map((asset) =>
        asset.id === assetId
          ? { ...asset, variants: [...(asset.variants ?? []), ...added].slice(0, MAX_ASSET_IMAGES - 1) }
          : asset,
      ),
    }))
  }

  /** index é a posição na galeria (1 = primeira variação). Os frames que a usavam voltam para a imagem principal. */
  function removeVariant(assetId: string, index: number) {
    updateCharacter((c) => {
      const next = {
        ...c,
        assets: c.assets.map((asset) =>
          asset.id === assetId ? { ...asset, variants: (asset.variants ?? []).filter((_, i) => i !== index - 1) } : asset,
        ),
      }
      return mapCharacterFrames(next, (f) => {
        const current = f.transforms[assetId]
        if (!current?.variant) return f
        const variant = current.variant === index ? 0 : current.variant > index ? current.variant - 1 : current.variant
        return { ...f, transforms: { ...f.transforms, [assetId]: { ...current, variant } } }
      })
    })
  }

  function deleteAsset(id: string) {
    updateCharacter((c) => {
      let next = c
      Object.entries(c.rig ?? {}).forEach(([childId, link]) => {
        if (link.parentId === id) next = detachAsset(next, childId)
      })
      next = detachAsset(next, id)
      const rig = { ...next.rig }
      delete rig[id]
      return mapCharacterFrames(
        { ...next, assets: next.assets.filter((asset) => asset.id !== id), rig },
        (f) => {
          const transforms = { ...f.transforms }
          delete transforms[id]
          return { ...f, transforms }
        },
      )
    })
    setSelectedAssetId((selected) => (selected === id ? null : selected))
  }

  function moveAsset(id: string, direction: -1 | 1) {
    updateCharacter((c) => {
      const index = c.assets.findIndex((asset) => asset.id === id)
      const target = index + direction
      if (index < 0 || target < 0 || target >= c.assets.length) return c
      const assets = [...c.assets]
      const [asset] = assets.splice(index, 1)
      assets.splice(target, 0, asset)
      return { ...c, assets }
    })
  }

  function connectAsset(childId: string, parentId: string) {
    updateCharacter((c) => attachAsset(c, childId, parentId, c.animations[0].frames[0]))
    setSelectedAssetId(childId)
  }

  function disconnectAsset(childId: string) {
    updateCharacter((c) => detachAsset(c, childId))
    setSelectedAssetId(childId)
  }

  function moveJoint(childId: string, point: Point) {
    updateCharacter((c) => {
      const next = updateJoint(c, childId, point, c.animations[0].frames[0])
      const referenceFrame = next.animations[0]?.frames[0]
      if (!referenceFrame) return c
      const bounds = getSubtreeBounds(next, getWorldTransforms(next, referenceFrame), childId)
      return bounds && !isBoundsInsideCanvas(bounds, next) ? c : next
    })
  }

  function dropAsset(assetId: string, point: Point) {
    if (!character.rig?.[assetId]) updateAssemblyTransform(assetId, point)
  }

  function applyGlobalScale(scope: 'frame' | 'all') {
    const value = clamp(globalScale || DEFAULT_SCALE, 0.01, 100)
    const apply = (f: Frame): Frame => ({
      ...f,
      transforms: Object.fromEntries(
        Object.entries(f.transforms).map(([id, transform]) => [id, { ...transform, scaleX: value, scaleY: value }]),
      ),
    })
    if (scope === 'frame') updateFrame(apply)
    else updateAnimation((a) => ({ ...a, frames: a.frames.map(apply) }))
  }

  function multiplyAllScales(factor: number) {
    updateFrame((f) => ({
      ...f,
      transforms: Object.fromEntries(
        Object.entries(f.transforms).map(([id, transform]) => [
          id,
          {
            ...transform,
            scaleX: clamp(transform.scaleX * factor, 0.01, 100),
            scaleY: clamp(transform.scaleY * factor, 0.01, 100),
          },
        ]),
      ),
    }))
  }

  function fitZoom() {
    const element = viewportRef.current
    if (!element) return
    const nextZoom = Math.min(
      (element.clientWidth - 64) / character.canvasWidth,
      (element.clientHeight - 64) / character.canvasHeight,
    )
    setZoom(clamp(nextZoom, 0.25, 32))
  }

  async function exportSpritesheet() {
    const layout = getSheetLayout(character, animation)
    const canvas = document.createElement('canvas')
    canvas.width = layout.width
    canvas.height = layout.height
    const context = canvas.getContext('2d')
    if (!context) return
    const images = await Promise.all(
      character.assets.map((asset) => Promise.all(getAssetImages(asset).map((image) => loadImage(image.src)))),
    )
    drawSpritesheet<CanvasImageSource>(context, character, animation, images)
    canvas.toBlob((blob) => {
      if (blob) downloadFile(`${character.name}-${animation.name}.png`, blob)
    }, 'image/png')
  }

  function saveProject() {
    downloadFile(
      'spriteforge.json',
      new Blob([JSON.stringify(project, null, 2)], { type: 'application/json' }),
    )
  }

  async function exportSprite() {
    setExportingSprite(true)
    try {
      await downloadCharacterSprite(character)
    } catch (error) {
      window.alert(error instanceof Error ? error.message : 'Não foi possível exportar o arquivo .sprite.')
    } finally {
      setExportingSprite(false)
    }
  }

  /** Adiciona o personagem do .sprite ao projeto. `nextMode` null = continua na aba atual. */
  function importSprite(sprite: SpriteFile, nextMode: WorkspaceMode | null = 'animation') {
    const normalized = normalizeSpriteCharacter(sprite)
    const imported = project.characters.some((candidate) => candidate.id === normalized.id)
      ? { ...cloneCharacter(normalized), name: normalized.name }
      : normalized
    setProject((currentProject) => ({ ...currentProject, characters: [...currentProject.characters, imported] }))
    setActiveCharacterId(imported.id)
    setActiveAnimationId(imported.animations[0].id)
    setActiveFrameIndex(0)
    setSelectedAssetId(null)
    setPlaying(false)
    if (nextMode) setMode(nextMode)
  }

  async function importSpriteFile(file: File) {
    importSprite(await readSpriteFile(file))
  }

  function useCharacterInAnimation(id: string) {
    selectCharacter(id)
    setMode('animation')
  }

  function editCharacterAssembly(id: string) {
    selectCharacter(id)
    setMode('assembly')
  }

  /** Fundo em vídeo da pasta fundos/. Só o nome é guardado; null volta ao fundo anterior (imagem ou xadrez). */
  function changeBackgroundVideo(videoName: string | null) {
    updateCharacter((current) => ({
      ...current,
      background: {
        ...current.background,
        mode: videoName ? 'video' : current.background.imageSrc ? 'image' : 'checker',
        videoName,
      },
    }))
  }

  function applyLibraryAnimations(sprite: SpriteFile) {
    const result = applySpriteAnimations(sprite, createSpriteFile(character))
    const applied = result.character.animations.find((candidate) => candidate.name === sprite.character.animations[0].name)
    updateCharacter((current) => ({
      ...current,
      spriteBindings: result.character.spriteBindings,
      basePose: result.character.basePose,
      animations: result.character.animations,
    }))
    if (applied) setActiveAnimationId(applied.id)
    setActiveFrameIndex(0)
    setSelectedAssetId(null)
    setPlaying(false)
    setMode('animation')
  }

  async function openProject(file: File) {
    try {
      const data = JSON.parse(await file.text()) as Project
      if (!data.characters?.length || !data.characters[0].animations?.length) throw new Error('invalid')
      const normalized = normalizeProject(data)
      setProject(normalized)
      setActiveCharacterId(normalized.characters[0].id)
      setActiveAnimationId(normalized.characters[0].animations[0].id)
      setActiveFrameIndex(0)
      setSelectedAssetId(null)
      setPlaying(false)
      setMode('assembly')
    } catch {
      window.alert('Arquivo de projeto inválido.')
    }
  }

  useEffect(() => {
    if (mode === 'animation') fitZoom()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [mode, character.id, character.canvasWidth, character.canvasHeight])

  useEffect(() => {
    function onKeyDown(event: KeyboardEvent) {
      const target = event.target as HTMLElement
      if (['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName) || target.isContentEditable) return
      const modifier = event.ctrlKey || event.metaKey
      if (modifier && event.key.toLowerCase() === 'd' && mode === 'animation') {
        event.preventDefault()
        duplicateFrame(frameIndex)
      } else if (modifier && event.key.toLowerCase() === 's') {
        event.preventDefault()
        saveProject()
      } else if (!modifier && event.code === 'Space' && mode === 'animation') {
        event.preventDefault()
        setPlaying((value) => !value)
      } else if (!modifier && !event.altKey && mode === 'animation' && selectedAssetId && /^[0-9]$/.test(event.key)) {
        // 1–9 e 0 escolhem a imagem (variação) do asset selecionado neste frame, ex.: a boca.
        const selected = character.assets.find((asset) => asset.id === selectedAssetId)
        const index = event.key === '0' ? 9 : Number(event.key) - 1
        if (selected && index < getAssetImages(selected).length) {
          event.preventDefault()
          updateTransform(selectedAssetId, { variant: index })
        }
      } else if (!modifier && !selectedAssetId && mode === 'animation' && (event.key === 'ArrowLeft' || event.key === 'ArrowRight')) {
        event.preventDefault()
        setPlaying(false)
        setActiveFrameIndex((index) => clamp(index + (event.key === 'ArrowRight' ? 1 : -1), 0, animation.frames.length - 1))
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  })

  useEffect(() => {
    if (!playing || mode !== 'animation') return
    const interval = window.setInterval(() => {
      setActiveFrameIndex((index) => {
        const last = animation.frames.length - 1
        if (index >= last) {
          if (animation.loop) return 0
          setPlaying(false)
          return last
        }
        return index + 1
      })
    }, 1000 / clamp(animation.fps || 8, 1, 60))
    return () => window.clearInterval(interval)
  }, [playing, mode, animation.fps, animation.loop, animation.frames.length])

  useEffect(() => {
    function onKeyDown(event: KeyboardEvent) {
      if (!selectedAssetId || playing) return
      const target = event.target as HTMLElement
      if (['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName)) return
      const step = event.shiftKey ? 10 : 1
      const linked = Boolean(character.rig?.[selectedAssetId])
      const current = frame.transforms[selectedAssetId]
      if (!current) return
      const update = mode === 'assembly' ? updateAssemblyTransform : updateTransform
      if (linked && (event.key === 'ArrowLeft' || event.key === 'ArrowRight')) {
        event.preventDefault()
        update(selectedAssetId, { rotation: current.rotation + (event.key === 'ArrowRight' ? step : -step) })
        return
      }
      const deltas: Record<string, [number, number]> = {
        ArrowLeft: [-step, 0],
        ArrowRight: [step, 0],
        ArrowUp: [0, -step],
        ArrowDown: [0, step],
      }
      const delta = deltas[event.key]
      if (!delta || linked) return
      event.preventDefault()
      update(selectedAssetId, { x: current.x + delta[0], y: current.y + delta[1] })
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [selectedAssetId, playing, frame, character, mode, updateAssemblyTransform, updateTransform])

  return (
    <div className="flex min-h-dvh flex-col overflow-auto bg-neutral-950 text-neutral-100 lg:h-dvh lg:overflow-hidden">
      <WorkspaceHeader
        mode={mode}
        connectionCount={countRigLinks(character)}
        onModeChange={changeMode}
        exportingSprite={exportingSprite}
        onSaveProject={saveProject}
        onOpenProject={openProject}
        onExportSprite={exportSprite}
        onOpenLibrary={() => setLibraryOpen(true)}
      />
      {mode === 'characters' ? (
        <CharactersView
          project={project}
          activeCharacterId={character.id}
          onSelectCharacter={selectCharacter}
          onUseInAnimation={useCharacterInAnimation}
          onEditAssembly={editCharacterAssembly}
          onAddCharacter={addCharacter}
          onDuplicateCharacter={duplicateCharacter}
          onRenameCharacter={renameCharacter}
          onDeleteCharacter={deleteCharacter}
          onAddVariants={addVariants}
          onRemoveVariant={removeVariant}
          onImportSprite={(sprite) => importSprite(sprite, null)}
          onImportSpriteFile={async (file) => importSprite(await readSpriteFile(file), null)}
        />
      ) : mode === 'assembly' ? (
        <AssemblyView
          character={character}
          frame={assemblyFrame}
          selectedAssetId={selectedAssetId}
          onSelectAsset={setSelectedAssetId}
          onUpdateTransform={updateAssemblyTransform}
          onImportFiles={importFiles}
          onDeleteAsset={deleteAsset}
          onMoveAsset={moveAsset}
          onAttachAsset={connectAsset}
          onDetachAsset={disconnectAsset}
          onUpdateJoint={moveJoint}
          onDropAsset={dropAsset}
          onEnterAnimation={() => changeMode('animation')}
        />
      ) : (
        <>
          <Toolbar
            playing={playing}
            fps={animation.fps}
            loop={animation.loop}
            zoom={zoom}
            onTogglePlay={() => setPlaying((value) => !value)}
            onFpsChange={(fps) => updateAnimation((a) => ({ ...a, fps: clamp(fps || 1, 1, 60) }))}
            onToggleLoop={() => updateAnimation((a) => ({ ...a, loop: !a.loop }))}
            onZoomChange={(value) => setZoom(clamp(value, 0.25, 32))}
            onFitZoom={fitZoom}
            onExportSpritesheet={exportSpritesheet}
          />
          <div className="flex min-h-0 flex-1">
            <main className="flex min-w-0 flex-1 flex-col">
              <div ref={viewportRef} className="min-h-0 flex-1 bg-neutral-800/40">
                <SpriteCanvas
                  character={character}
                  frame={frame}
                  zoom={zoom}
                  playing={playing}
                  selectedAssetId={selectedAssetId}
                  onSelectAsset={setSelectedAssetId}
                  onUpdateTransform={updateTransform}
                  mode="animation"
                />
              </div>
              <CharacterGallery
                project={project}
                activeCharacterId={character.id}
                onSelectCharacter={selectCharacter}
                onImportSprite={(sprite) => importSprite(sprite, null)}
              />
              <CharacterBar
                project={project}
                activeCharacterId={character.id}
                activeAnimationId={animation.id}
                onSelectCharacter={selectCharacter}
                onSelectAnimation={selectAnimation}
                onAddCharacter={addCharacter}
                onDuplicateCharacter={duplicateCharacter}
                onRenameCharacter={renameCharacter}
                onDeleteCharacter={deleteCharacter}
                onAddAnimation={addAnimation}
                onRenameAnimation={renameAnimation}
                onDeleteAnimation={deleteAnimation}
                onChangeBackgroundVideo={changeBackgroundVideo}
              />
              <FrameStrip
                character={character}
                animation={animation}
                activeFrameIndex={frameIndex}
                playing={playing}
                onSelectFrame={(index) => {
                  setActiveFrameIndex(index)
                  setPlaying(false)
                }}
                onDuplicateFrame={duplicateFrame}
                onDeleteFrame={deleteFrame}
                onMoveFrame={moveFrame}
                onAddBlankFrame={addBlankFrame}
              />
            </main>
            <AssetPanel
              character={character}
              frame={frame}
              selectedAssetId={selectedAssetId}
              defaultScale={defaultScale}
              globalScale={globalScale}
              onSelectAsset={setSelectedAssetId}
              onImportFiles={importFiles}
              onDeleteAsset={deleteAsset}
              onAddVariants={addVariants}
              onRemoveVariant={removeVariant}
              onMoveAsset={moveAsset}
              onUpdateTransform={updateTransform}
              onSetDefaultScale={setDefaultScale}
              onSetGlobalScale={setGlobalScale}
              onApplyGlobalScale={applyGlobalScale}
              onMultiplyAllScales={multiplyAllScales}
            />
          </div>
        </>
      )}
      <SpriteLibraryDialog
        open={libraryOpen}
        currentCharacterName={character.name}
        onOpenChange={setLibraryOpen}
        onImportSprite={importSprite}
        onImportFile={importSpriteFile}
        onApplyAnimations={applyLibraryAnimations}
      />
    </div>
  )
}
