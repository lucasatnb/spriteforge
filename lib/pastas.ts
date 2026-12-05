/**
 * Pastas do projeto no disco — só roda no servidor (usa node:fs).
 *
 *   personagens/  arquivos .sprite (um por personagem articulado)
 *   fundos/       vídeos .mp4 usados como fundo das animações
 *
 * As rotas /api/personagens e /api/fundos são finas: toda a regra fica aqui para poder ser testada.
 */
import { existsSync } from 'node:fs'
import { mkdir, readdir, readFile, rename, stat, unlink, writeFile } from 'node:fs/promises'
import { basename, extname, join, resolve } from 'node:path'
import {
  makeSpriteLibraryEntry,
  parseSpriteFile,
  serializeSpriteFile,
  slugifySpriteName,
  type SpriteFile,
  type SpriteLibraryEntry,
} from './sprite-format'

export const PASTA_PERSONAGENS = 'personagens'
export const PASTA_FUNDOS = 'fundos'
export const EXTENSAO_PERSONAGEM = ['.sprite'] as const
export const EXTENSOES_FUNDO = ['.mp4', '.webm', '.mov', '.m4v'] as const
export const LIMITE_SPRITE_BYTES = 200 * 1024 * 1024

export class ErroPasta extends Error {
  constructor(
    message: string,
    readonly status: number = 400,
  ) {
    super(message)
    this.name = 'ErroPasta'
  }
}

export function raizDoProjeto(): string {
  return resolve(process.env.SPRITEFORGE_RAIZ || process.cwd())
}

export function pastaPersonagens(raiz: string = raizDoProjeto()): string {
  return join(raiz, PASTA_PERSONAGENS)
}

export function pastaFundos(raiz: string = raizDoProjeto()): string {
  return join(raiz, PASTA_FUNDOS)
}

/** Só aceita um nome simples de arquivo com uma das extensões; qualquer tentativa de sair da pasta vira null. */
export function nomeDeArquivoSeguro(nome: string, extensoes: readonly string[]): string | null {
  const limpo = nome.trim()
  if (!limpo || limpo.length > 200) return null
  if (limpo !== basename(limpo) || /[\\/\0]/.test(limpo) || limpo.startsWith('.')) return null
  return extensoes.includes(extname(limpo).toLowerCase()) ? limpo : null
}

/**
 * As rotas gravam arquivos no disco, então só respondem a páginas abertas no próprio computador
 * (localhost) e a requisições que partiram da mesma origem.
 */
export function origemConfiavel(origin: string | null, host: string | null, permitirRede = false): boolean {
  if (!host) return false
  if (!permitirRede) {
    const nomeDoHost = host.replace(/:\d+$/, '').replace(/^\[|\]$/g, '').toLowerCase()
    if (!['localhost', '127.0.0.1', '::1'].includes(nomeDoHost)) return false
  }
  if (!origin) return true
  try {
    return new URL(origin).host.toLowerCase() === host.toLowerCase()
  } catch {
    return false
  }
}

// --------------------------------------------------------------------------- personagens

export type PersonagemInfo = SpriteLibraryEntry & {
  /** Total de imagens: a principal de cada peça mais as variações. */
  imagens: number
  articulacoes: number
  bytes: number
}

export type ErroDeArquivo = { file: string; mensagem: string }

export async function listarPersonagens(raiz?: string): Promise<{ sprites: PersonagemInfo[]; erros: ErroDeArquivo[] }> {
  const pasta = pastaPersonagens(raiz)
  if (!existsSync(pasta)) return { sprites: [], erros: [] }
  const arquivos = (await readdir(pasta))
    .filter((arquivo) => nomeDeArquivoSeguro(arquivo, EXTENSAO_PERSONAGEM))
    .sort((a, b) => a.localeCompare(b, 'pt-BR'))
  const sprites: PersonagemInfo[] = []
  const erros: ErroDeArquivo[] = []
  for (const arquivo of arquivos) {
    try {
      const caminho = join(pasta, arquivo)
      const sprite = parseSpriteFile(await readFile(caminho, 'utf8'))
      sprites.push({
        ...makeSpriteLibraryEntry(sprite, arquivo),
        imagens: sprite.character.assets.reduce((total, asset) => total + 1 + (asset.variants?.length ?? 0), 0),
        articulacoes: Object.keys(sprite.character.rig ?? {}).length,
        bytes: (await stat(caminho)).size,
      })
    } catch (erro) {
      erros.push({ file: arquivo, mensagem: erro instanceof Error ? erro.message : String(erro) })
    }
  }
  return { sprites, erros }
}

export async function lerPersonagem(nome: string, raiz?: string): Promise<string | null> {
  const arquivo = nomeDeArquivoSeguro(nome, EXTENSAO_PERSONAGEM)
  if (!arquivo) return null
  const caminho = join(pastaPersonagens(raiz), arquivo)
  return existsSync(caminho) ? readFile(caminho, 'utf8') : null
}

/** Valida o .sprite e grava em personagens/. O nome do arquivo sai do nome do personagem, a menos que seja informado. */
export async function salvarPersonagem(
  texto: string,
  opcoes: { nome?: string; sobrescrever?: boolean; raiz?: string } = {},
): Promise<{ arquivo: string; sprite: SpriteFile }> {
  if (Buffer.byteLength(texto) > LIMITE_SPRITE_BYTES) throw new ErroPasta('O arquivo .sprite é grande demais.', 413)
  let sprite: SpriteFile
  try {
    sprite = parseSpriteFile(texto)
  } catch (erro) {
    throw new ErroPasta(erro instanceof Error ? erro.message : 'O arquivo .sprite é inválido.', 422)
  }
  const base = slugifySpriteName((opcoes.nome ?? sprite.name).replace(/\.sprite$/i, ''))
  const arquivo = `${base}.sprite`
  const pasta = pastaPersonagens(opcoes.raiz)
  const destino = join(pasta, arquivo)
  if (existsSync(destino) && !opcoes.sobrescrever) {
    throw new ErroPasta(`Já existe ${arquivo} na pasta personagens/.`, 409)
  }
  await mkdir(pasta, { recursive: true })
  const temporario = `${destino}.tmp`
  await writeFile(temporario, serializeSpriteFile(sprite), 'utf8')
  await rename(temporario, destino)
  return { arquivo, sprite }
}

export async function excluirPersonagem(nome: string, raiz?: string): Promise<boolean> {
  const arquivo = nomeDeArquivoSeguro(nome, EXTENSAO_PERSONAGEM)
  if (!arquivo) return false
  const caminho = join(pastaPersonagens(raiz), arquivo)
  if (!existsSync(caminho)) return false
  await unlink(caminho)
  return true
}

// --------------------------------------------------------------------------- fundos

export type FundoInfo = { file: string; name: string; bytes: number }

export async function listarFundos(raiz?: string): Promise<FundoInfo[]> {
  const pasta = pastaFundos(raiz)
  if (!existsSync(pasta)) return []
  const arquivos = (await readdir(pasta))
    .filter((arquivo) => nomeDeArquivoSeguro(arquivo, EXTENSOES_FUNDO))
    .sort((a, b) => a.localeCompare(b, 'pt-BR'))
  return Promise.all(
    arquivos.map(async (arquivo) => ({
      file: arquivo,
      name: arquivo.replace(/\.[^.]+$/, ''),
      bytes: (await stat(join(pasta, arquivo))).size,
    })),
  )
}

export function caminhoDoFundo(nome: string, raiz?: string): string | null {
  const arquivo = nomeDeArquivoSeguro(nome, EXTENSOES_FUNDO)
  if (!arquivo) return null
  const caminho = join(pastaFundos(raiz), arquivo)
  return existsSync(caminho) ? caminho : null
}

export function tipoDoVideo(nome: string): string {
  return (
    ({ '.mp4': 'video/mp4', '.m4v': 'video/mp4', '.webm': 'video/webm', '.mov': 'video/quicktime' } as Record<string, string>)[
      extname(nome).toLowerCase()
    ] ?? 'application/octet-stream'
  )
}

/** Interpreta o cabeçalho Range (o <video> usa para avançar e voltar). null = sem Range; 'invalido' = 416. */
export function intervaloHttp(cabecalho: string | null, tamanho: number): { inicio: number; fim: number } | 'invalido' | null {
  if (!cabecalho) return null
  const partes = /^bytes=(\d*)-(\d*)$/.exec(cabecalho.trim())
  if (!partes || (partes[1] === '' && partes[2] === '')) return 'invalido'
  let inicio: number
  let fim: number
  if (partes[1] === '') {
    const ultimos = Number(partes[2])
    inicio = Math.max(0, tamanho - ultimos)
    fim = tamanho - 1
  } else {
    inicio = Number(partes[1])
    fim = partes[2] === '' ? tamanho - 1 : Math.min(Number(partes[2]), tamanho - 1)
  }
  if (!Number.isFinite(inicio) || !Number.isFinite(fim) || inicio > fim || inicio >= tamanho) return 'invalido'
  return { inicio, fim }
}
