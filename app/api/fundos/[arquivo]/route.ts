import { createReadStream } from 'node:fs'
import { stat } from 'node:fs/promises'
import { Readable } from 'node:stream'
import { NextResponse } from 'next/server'
import { caminhoDoFundo, intervaloHttp, origemConfiavel, tipoDoVideo } from '@/lib/pastas'

export const runtime = 'nodejs'
export const dynamic = 'force-dynamic'

type Contexto = { params: Promise<{ arquivo: string }> }

/** Entrega o vídeo com suporte a Range, para o <video> poder repetir e avançar sem baixar tudo. */
export async function GET(request: Request, contexto: Contexto) {
  if (!origemConfiavel(null, request.headers.get('host'), process.env.SPRITEFORGE_PERMITIR_REDE === '1')) {
    return NextResponse.json({ erro: 'Origem não permitida.' }, { status: 403 })
  }
  const { arquivo } = await contexto.params
  const nome = decodeURIComponent(arquivo)
  const caminho = caminhoDoFundo(nome)
  if (!caminho) return NextResponse.json({ erro: `Fundo não encontrado: ${nome}` }, { status: 404 })

  const { size } = await stat(caminho)
  const intervalo = intervaloHttp(request.headers.get('range'), size)
  const cabecalhos: Record<string, string> = {
    'Content-Type': tipoDoVideo(nome),
    'Accept-Ranges': 'bytes',
    'Cache-Control': 'no-cache',
  }
  if (intervalo === 'invalido') {
    return new Response(null, { status: 416, headers: { ...cabecalhos, 'Content-Range': `bytes */${size}` } })
  }
  const inicio = intervalo?.inicio ?? 0
  const fim = intervalo?.fim ?? size - 1
  const corpo = Readable.toWeb(createReadStream(caminho, { start: inicio, end: fim })) as ReadableStream
  return new Response(corpo, {
    status: intervalo ? 206 : 200,
    headers: {
      ...cabecalhos,
      'Content-Length': String(fim - inicio + 1),
      ...(intervalo ? { 'Content-Range': `bytes ${inicio}-${fim}/${size}` } : {}),
    },
  })
}
