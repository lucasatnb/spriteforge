import { NextResponse } from 'next/server'
import { excluirPersonagem, lerPersonagem, origemConfiavel } from '@/lib/pastas'

export const runtime = 'nodejs'
export const dynamic = 'force-dynamic'

type Contexto = { params: Promise<{ arquivo: string }> }

const permitirRede = () => process.env.SPRITEFORGE_PERMITIR_REDE === '1'

export async function GET(request: Request, contexto: Contexto) {
  if (!origemConfiavel(null, request.headers.get('host'), permitirRede())) {
    return NextResponse.json({ erro: 'Origem não permitida.' }, { status: 403 })
  }
  const { arquivo } = await contexto.params
  const texto = await lerPersonagem(decodeURIComponent(arquivo))
  if (texto === null) return NextResponse.json({ erro: `Personagem não encontrado: ${arquivo}` }, { status: 404 })
  return new Response(texto, { headers: { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' } })
}

export async function DELETE(request: Request, contexto: Contexto) {
  if (!origemConfiavel(request.headers.get('origin'), request.headers.get('host'), permitirRede())) {
    return NextResponse.json({ erro: 'Origem não permitida.' }, { status: 403 })
  }
  const { arquivo } = await contexto.params
  const apagado = await excluirPersonagem(decodeURIComponent(arquivo))
  if (!apagado) return NextResponse.json({ erro: `Personagem não encontrado: ${arquivo}` }, { status: 404 })
  return NextResponse.json({ ok: true })
}
