export type Point = {
  x: number
  y: number
}

export type Transform = {
  x: number
  y: number
  scaleX: number
  scaleY: number
  rotation: number
  opacity: number
  visible: boolean
  flipX: boolean
  /** Qual imagem do asset aparece neste frame: 0 = a principal, n = asset.variants[n - 1]. */
  variant?: number
}

/** Imagem alternativa do mesmo asset (ex.: as bocas). Usa o mesmo encaixe e a mesma articulação. */
export type AssetVariant = {
  id: string
  name: string
  src: string
  width: number
  height: number
}

export type Asset = {
  id: string
  name: string
  src: string
  width: number
  height: number
  variants?: AssetVariant[]
}

/**
 * A ligação guarda o encaixe em coordenadas locais das duas peças.
 * A posição e a rotação do filho passam a ser calculadas a partir do pai.
 */
export type RigLink = {
  parentId: string
  parentAnchor: Point
  childAnchor: Point
}

export type Rig = Record<string, RigLink>

export type Frame = {
  id: string
  transforms: Record<string, Transform>
}

export type Animation = {
  id: string
  name: string
  fps: number
  loop: boolean
  frames: Frame[]
}

export type BackgroundMode = 'checker' | 'solid' | 'image' | 'video'

export type SpriteSlot =
  | 'root'
  | 'torso'
  | 'head'
  | 'upperArmRight'
  | 'lowerArmRight'
  | 'handRight'
  | 'upperArmLeft'
  | 'lowerArmLeft'
  | 'handLeft'
  | 'upperLegRight'
  | 'lowerLegRight'
  | 'footRight'
  | 'upperLegLeft'
  | 'lowerLegLeft'
  | 'footLeft'

export type SpriteBindings = Partial<Record<SpriteSlot, string>>

export type Character = {
  id: string
  name: string
  canvasWidth: number
  canvasHeight: number
  background: {
    mode: BackgroundMode
    color: string
    imageSrc: string | null
    showInExport: boolean
    /** Nome de um vídeo .mp4 da pasta fundos/ (modo 'video'). Só o nome: o vídeo não vai dentro do .sprite. */
    videoName?: string | null
  }
  assets: Asset[]
  rig?: Rig
  spriteBindings?: SpriteBindings
  /** Pose de referência fixa do retargeting. Não depende da ordem das animações. */
  basePose?: Frame
  animations: Animation[]
}

export type Project = {
  version: 1
  characters: Character[]
}

export type WorkspaceMode = 'characters' | 'assembly' | 'animation'
