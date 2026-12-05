/**
 * Lado do navegador das pastas personagens/ e fundos/: fala com as rotas /api/personagens e /api/fundos.
 * Nada aqui usa node:fs — os tipos vêm de ./pastas só como `import type`.
 */
import type { ErroDeArquivo, FundoInfo, PersonagemInfo } from './pastas'

export type { ErroDeArquivo, FundoInfo, PersonagemInfo }

export type ListaDePersonagens = { sprites: PersonagemInfo[]; erros: ErroDeArquivo[] }

/** URL pela qual o editor toca um vídeo da pasta fundos/. */
export function urlDoFundo(nome: string): string {
  return `/api/fundos/${encodeURIComponent(nome)}`
}

export function urlDoPersonagem(arquivo: string): string {
  return `/api/personagens/${encodeURIComponent(arquivo)}`
}

async function mensagemDeErro(resposta: Response, padrao: string): Promise<string> {
  try {
    const dados = (await resposta.json()) as { erro?: string }
    return dados.erro ?? padrao
  } catch {
    return padrao
  }
}

export async function carregarPersonagens(): Promise<ListaDePersonagens> {
  const resposta = await fetch('/api/personagens', { cache: 'no-store' })
  if (!resposta.ok) throw new Error('As pastas só funcionam com o editor aberto pelo INICIAR.bat (ou pnpm dev).')
  const dados = (await resposta.json()) as Partial<ListaDePersonagens>
  if (!Array.isArray(dados.sprites)) throw new Error('A lista de personagens veio num formato inesperado.')
  return { sprites: dados.sprites, erros: dados.erros ?? [] }
}

export async function carregarFundos(): Promise<FundoInfo[]> {
  const resposta = await fetch('/api/fundos', { cache: 'no-store' })
  if (!resposta.ok) throw new Error('As pastas só funcionam com o editor aberto pelo INICIAR.bat (ou pnpm dev).')
  const dados = (await resposta.json()) as { fundos?: FundoInfo[] }
  return Array.isArray(dados.fundos) ? dados.fundos : []
}

export async function baixarTextoDoPersonagem(arquivo: string): Promise<string> {
  const resposta = await fetch(urlDoPersonagem(arquivo), { cache: 'no-store' })
  if (!resposta.ok) throw new Error(await mensagemDeErro(resposta, `Não foi possível abrir ${arquivo}.`))
  return resposta.text()
}

/** Grava o .sprite em personagens/. Devolve o nome do arquivo criado. */
export async function gravarPersonagem(texto: string, opcoes: { nome?: string; sobrescrever?: boolean } = {}): Promise<string> {
  const consulta = new URLSearchParams()
  if (opcoes.nome) consulta.set('nome', opcoes.nome)
  if (opcoes.sobrescrever) consulta.set('sobrescrever', '1')
  const resposta = await fetch(`/api/personagens?${consulta.toString()}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: texto,
  })
  if (!resposta.ok) {
    const erro = new Error(await mensagemDeErro(resposta, 'Não foi possível gravar na pasta personagens/.')) as Error & { status?: number }
    erro.status = resposta.status
    throw erro
  }
  return ((await resposta.json()) as { arquivo: string }).arquivo
}

export async function apagarPersonagem(arquivo: string): Promise<void> {
  const resposta = await fetch(urlDoPersonagem(arquivo), { method: 'DELETE' })
  if (!resposta.ok) throw new Error(await mensagemDeErro(resposta, `Não foi possível excluir ${arquivo}.`))
}
