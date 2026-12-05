import { NextResponse } from 'next/server'
import { ErroPasta, listarPersonagens, origemConfiavel, pastaPersonagens, salvarPersonagem } from '@/lib/pastas'

export const runtime = 'nodejs'
export const dynamic = 'force-dynamic'

const permitirRede = () => process.env.SPRITEFORGE_PERMITIR_REDE === '1'

function recusar() {
  return NextResponse.json({ erro: 'Origem não permitida.' }, { status: 403 })
}

/** Lista os .sprite da pasta personagens/. */
export async function GET(request: Request) {
  if (!origemConfiavel(null, request.headers.get('host'), permitirRede())) return recusar()
  const { sprites, erros } = await listarPersonagens()
  return NextResponse.json({ pasta: pastaPersonagens(), sprites, erros })
}

/** Grava o corpo (JSON do .sprite) em personagens/. ?nome=heroi define o arquivo; ?sobrescrever=1 troca um existente. */
export async function POST(request: Request) {
  if (!origemConfiavel(request.headers.get('origin'), request.headers.get('host'), permitirRede())) return recusar()
  const consulta = new URL(request.url).searchParams
  try {
    const { arquivo, sprite } = await salvarPersonagem(await request.text(), {
      nome: consulta.get('nome') ?? undefined,
      sobrescrever: consulta.get('sobrescrever') === '1',
    })
    return NextResponse.json({ arquivo, nome: sprite.name })
  } catch (erro) {
    if (erro instanceof ErroPasta) return NextResponse.json({ erro: erro.message }, { status: erro.status })
    return NextResponse.json({ erro: 'Não foi possível gravar o personagem.' }, { status: 500 })
  }
}
