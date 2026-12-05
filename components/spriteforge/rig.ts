import type { Character, Frame, Point, RigLink, Transform } from './types'

const FALLBACK_TRANSFORM: Transform = {
  x: 0,
  y: 0,
  scaleX: 1,
  scaleY: 1,
  rotation: 0,
  opacity: 1,
  visible: true,
  flipX: false,
}

/** Aplica a mesma mudança estrutural a todos os frames e à pose base. */
export function mapCharacterFrames(character: Character, change: (frame: Frame) => Frame): Character {
  return {
    ...character,
    ...(character.basePose ? { basePose: change(character.basePose) } : {}),
    animations: character.animations.map((animation) => ({ ...animation, frames: animation.frames.map(change) })),
  }
}

export function rawTransform(frame: Frame, assetId: string): Transform {
  return frame.transforms[assetId] ?? { ...FALLBACK_TRANSFORM }
}

export function rotateVector(point: Point, degrees: number): Point {
  const angle = (degrees * Math.PI) / 180
  const cos = Math.cos(angle)
  const sin = Math.sin(angle)
  return { x: point.x * cos - point.y * sin, y: point.x * sin + point.y * cos }
}

function signedScaleX(transform: Transform): number {
  return transform.flipX ? -transform.scaleX : transform.scaleX
}

export function localPointToWorld(point: Point, transform: Transform): Point {
  const rotated = rotateVector(
    { x: point.x * signedScaleX(transform), y: point.y * transform.scaleY },
    transform.rotation,
  )
  return { x: transform.x + rotated.x, y: transform.y + rotated.y }
}

export function worldPointToLocal(point: Point, transform: Transform): Point {
  const translated = { x: point.x - transform.x, y: point.y - transform.y }
  const unrotated = rotateVector(translated, -transform.rotation)
  const scaleX = signedScaleX(transform) || 1
  const scaleY = transform.scaleY || 1
  return { x: unrotated.x / scaleX, y: unrotated.y / scaleY }
}

function divide(value: number, divisor: number, fallback = 1): number {
  return Math.abs(divisor) > 0.0001 ? value / divisor : fallback
}

/**
 * Resolve a pose world-space de todas as peças. Para uma peça conectada,
 * `rotation` e `scale` no frame são locais ao pai; x/y são derivados do encaixe.
 */
export function getWorldTransforms(character: Character, frame: Frame): Record<string, Transform> {
  const world: Record<string, Transform> = {}
  const visiting = new Set<string>()

  function resolve(assetId: string): Transform {
    if (world[assetId]) return world[assetId]
    const raw = rawTransform(frame, assetId)
    const link = character.rig?.[assetId]

    if (!link || link.parentId === assetId || visiting.has(assetId)) {
      world[assetId] = { ...raw }
      return world[assetId]
    }

    visiting.add(assetId)
    const parentExists = character.assets.some((asset) => asset.id === link.parentId)
    if (!parentExists) {
      visiting.delete(assetId)
      world[assetId] = { ...raw }
      return world[assetId]
    }

    const parent = resolve(link.parentId)
    const rotation = parent.rotation + raw.rotation
    const scaleX = parent.scaleX * raw.scaleX
    const scaleY = parent.scaleY * raw.scaleY
    const flipX = parent.flipX !== raw.flipX
    const parentJoint = localPointToWorld(link.parentAnchor, parent)
    const childAnchor = rotateVector(
      { x: link.childAnchor.x * (flipX ? -scaleX : scaleX), y: link.childAnchor.y * scaleY },
      rotation,
    )

    world[assetId] = {
      ...raw,
      x: parentJoint.x - childAnchor.x,
      y: parentJoint.y - childAnchor.y,
      rotation,
      scaleX,
      scaleY,
      flipX,
      opacity: parent.opacity * raw.opacity,
      visible: parent.visible && raw.visible,
    }
    visiting.delete(assetId)
    return world[assetId]
  }

  character.assets.forEach((asset) => resolve(asset.id))
  return world
}

export function getJointPosition(
  character: Character,
  assetId: string,
  world: Record<string, Transform>,
): Point | null {
  const link = character.rig?.[assetId]
  if (!link) return null
  const parent = world[link.parentId]
  return parent ? localPointToWorld(link.parentAnchor, parent) : null
}

export function wouldCreateCycle(character: Character, childId: string, parentId: string): boolean {
  let current: string | null = parentId
  const visited = new Set<string>()
  while (current && !visited.has(current)) {
    if (current === childId) return true
    visited.add(current)
    current = character.rig?.[current]?.parentId ?? null
  }
  return false
}

export function getDescendantIds(character: Character, assetId: string): string[] {
  const descendants: string[] = []
  const visit = (parentId: string) => {
    character.assets.forEach((asset) => {
      if (character.rig?.[asset.id]?.parentId !== parentId) return
      descendants.push(asset.id)
      visit(asset.id)
    })
  }
  visit(assetId)
  return descendants
}

export type CanvasBounds = {
  minX: number
  minY: number
  maxX: number
  maxY: number
}

const CANVAS_EPSILON = 0.01

/** Calcula os limites reais da peça e de todos os seus descendentes, já rotacionados e escalados. */
export function getSubtreeBounds(
  character: Character,
  world: Record<string, Transform>,
  rootAssetId: string,
): CanvasBounds | null {
  const subtreeIds = new Set([rootAssetId, ...getDescendantIds(character, rootAssetId)])
  let bounds: CanvasBounds | null = null

  character.assets.forEach((asset) => {
    if (!subtreeIds.has(asset.id)) return
    const transform = world[asset.id]
    if (!transform?.visible) return

    const halfWidth = asset.width / 2
    const halfHeight = asset.height / 2
    const corners = [
      { x: -halfWidth, y: -halfHeight },
      { x: halfWidth, y: -halfHeight },
      { x: halfWidth, y: halfHeight },
      { x: -halfWidth, y: halfHeight },
    ]

    corners.forEach((corner) => {
      const point = localPointToWorld(corner, transform)
      if (!bounds) {
        bounds = { minX: point.x, minY: point.y, maxX: point.x, maxY: point.y }
        return
      }
      bounds.minX = Math.min(bounds.minX, point.x)
      bounds.minY = Math.min(bounds.minY, point.y)
      bounds.maxX = Math.max(bounds.maxX, point.x)
      bounds.maxY = Math.max(bounds.maxY, point.y)
    })
  })

  return bounds
}

export function isBoundsInsideCanvas(bounds: CanvasBounds, character: Character): boolean {
  return (
    bounds.minX >= -CANVAS_EPSILON &&
    bounds.minY >= -CANVAS_EPSILON &&
    bounds.maxX <= character.canvasWidth + CANVAS_EPSILON &&
    bounds.maxY <= character.canvasHeight + CANVAS_EPSILON
  )
}

function axisCorrection(min: number, max: number, canvasSize: number): number {
  if (max - min > canvasSize) return canvasSize / 2 - (min + max) / 2
  if (min < 0) return -min
  if (max > canvasSize) return canvasSize - max
  return 0
}

/**
 * Mantém a subárvore editada dentro do canvas. Peças soltas são transladadas;
 * em peças conectadas, uma rotação/escala que atravesse o limite é recusada.
 */
export function constrainAssemblyTransform(
  character: Character,
  frame: Frame,
  assetId: string,
  patch: Partial<Transform>,
): Partial<Transform> {
  if (!character.assets.some((asset) => asset.id === assetId)) return patch

  const current = rawTransform(frame, assetId)
  const requested: Transform = { ...current, ...patch }
  const worldFor = (transform: Transform) => getWorldTransforms(character, {
    ...frame,
    transforms: { ...frame.transforms, [assetId]: transform },
  })

  let world = worldFor(requested)
  let bounds = getSubtreeBounds(character, world, assetId)
  if (!bounds || isBoundsInsideCanvas(bounds, character)) return patch

  if (character.rig?.[assetId]) {
    const constrained = { ...patch }
    if (patch.rotation !== undefined) constrained.rotation = current.rotation
    if (patch.scaleX !== undefined) constrained.scaleX = current.scaleX
    if (patch.scaleY !== undefined) constrained.scaleY = current.scaleY
    return constrained
  }

  let adjusted = false
  const exceedsCanvas = () => bounds !== null && (
    bounds.maxX - bounds.minX > character.canvasWidth + CANVAS_EPSILON ||
    bounds.maxY - bounds.minY > character.canvasHeight + CANVAS_EPSILON
  )

  if (exceedsCanvas() && (
    patch.rotation !== undefined || patch.scaleX !== undefined || patch.scaleY !== undefined
  )) {
    requested.rotation = current.rotation
    requested.scaleX = current.scaleX
    requested.scaleY = current.scaleY
    adjusted = true
    world = worldFor(requested)
    bounds = getSubtreeBounds(character, world, assetId)
  }

  // Projetos antigos podem abrir com uma peça maior que o canvas; nesse caso,
  // reduzir a raiz é a única forma de voltar a exibi-la completamente.
  if (bounds && exceedsCanvas()) {
    const factor = Math.min(
      character.canvasWidth / (bounds.maxX - bounds.minX),
      character.canvasHeight / (bounds.maxY - bounds.minY),
      1,
    )
    if (Number.isFinite(factor) && factor > 0) {
      requested.scaleX *= factor
      requested.scaleY *= factor
      adjusted = true
      world = worldFor(requested)
      bounds = getSubtreeBounds(character, world, assetId)
    }
  }

  if (!bounds) return patch
  const correctionX = axisCorrection(bounds.minX, bounds.maxX, character.canvasWidth)
  const correctionY = axisCorrection(bounds.minY, bounds.maxY, character.canvasHeight)
  if (!adjusted && correctionX === 0 && correctionY === 0) return patch

  return {
    ...patch,
    x: requested.x + correctionX,
    y: requested.y + correctionY,
    ...(adjusted ? {
      rotation: requested.rotation,
      scaleX: requested.scaleX,
      scaleY: requested.scaleY,
    } : {}),
  }
}

export function getRootAssetIds(character: Character): string[] {
  return character.assets
    .filter((asset) => {
      const parentId = character.rig?.[asset.id]?.parentId
      return !parentId || !character.assets.some((candidate) => candidate.id === parentId)
    })
    .map((asset) => asset.id)
}

function makeLinkFromPose(
  character: Character,
  frame: Frame,
  childId: string,
  parentId: string,
): RigLink | null {
  const world = getWorldTransforms(character, frame)
  const parent = world[parentId]
  const child = world[childId]
  if (!parent || !child) return null

  // O ponto médio entre os centros produz um encaixe útil para qualquer PNG,
  // sem exigir que o usuário marque pivôs manualmente.
  const joint = { x: (parent.x + child.x) / 2, y: (parent.y + child.y) / 2 }
  return {
    parentId,
    parentAnchor: worldPointToLocal(joint, parent),
    childAnchor: worldPointToLocal(joint, child),
  }
}

/** Conecta uma peça e converte seus transforms para o espaço local do pai. */
export function attachAsset(
  character: Character,
  childId: string,
  parentId: string,
  referenceFrame: Frame,
): Character {
  if (childId === parentId || wouldCreateCycle(character, childId, parentId)) return character
  if (!character.assets.some((asset) => asset.id === childId)) return character
  if (!character.assets.some((asset) => asset.id === parentId)) return character

  const link = makeLinkFromPose(character, referenceFrame, childId, parentId)
  if (!link) return character

  const convert = (frame: Frame): Frame => {
    const world = getWorldTransforms(character, frame)
    const parent = world[parentId]
    const child = world[childId]
    if (!parent || !child) return frame
    const current = rawTransform(frame, childId)
    const next: Transform = {
      ...current,
      x: child.x,
      y: child.y,
      rotation: child.rotation - parent.rotation,
      scaleX: divide(child.scaleX, parent.scaleX),
      scaleY: divide(child.scaleY, parent.scaleY),
      flipX: child.flipX !== parent.flipX,
      opacity: divide(child.opacity, parent.opacity, current.opacity),
    }
    return { ...frame, transforms: { ...frame.transforms, [childId]: next } }
  }

  return {
    ...mapCharacterFrames(character, convert),
    rig: { ...character.rig, [childId]: link },
  }
}

/** Remove somente a ligação escolhida; os filhos dela continuam conectados. */
export function detachAsset(character: Character, childId: string): Character {
  if (!character.rig?.[childId]) return character
  const convert = (frame: Frame): Frame => {
    const world = getWorldTransforms(character, frame)[childId]
    if (!world) return frame
    const current = rawTransform(frame, childId)
    return {
      ...frame,
      transforms: {
        ...frame.transforms,
        [childId]: { ...current, ...world, visible: current.visible },
      },
    }
  }
  const rig = { ...character.rig }
  delete rig[childId]
  return { ...mapCharacterFrames(character, convert), rig }
}

/** Move o ponto de encaixe sem soltar a peça do pai. */
export function updateJoint(
  character: Character,
  childId: string,
  joint: Point,
  referenceFrame: Frame,
): Character {
  const link = character.rig?.[childId]
  if (!link) return character
  const parent = getWorldTransforms(character, referenceFrame)[link.parentId]
  if (!parent) return character
  return {
    ...character,
    rig: {
      ...character.rig,
      [childId]: { ...link, parentAnchor: worldPointToLocal(joint, parent) },
    },
  }
}

export function countRigLinks(character: Character): number {
  return character.assets.reduce(
    (count, asset) => count + (character.rig?.[asset.id] ? 1 : 0),
    0,
  )
}
