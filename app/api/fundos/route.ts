import { NextResponse } from 'next/server'
import { listarFundos, origemConfiavel, pastaFundos } from '@/lib/pastas'

export const runtime = 'nodejs'
export const dynamic = 'force-dynamic'

/** Lista os vídeos da pasta fundos/. Para adicionar um fundo, copie o .mp4 para essa pasta. */
export async function GET(request: Request) {
  if (!origemConfiavel(null, request.headers.get('host'), process.env.SPRITEFORGE_PERMITIR_REDE === '1')) {
    return NextResponse.json({ erro: 'Origem não permitida.' }, { status: 403 })
  }
  return NextResponse.json({ pasta: pastaFundos(), fundos: await listarFundos() })
}
