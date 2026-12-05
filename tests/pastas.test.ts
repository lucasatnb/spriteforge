import assert from 'node:assert/strict'
import { mkdtemp, mkdir, writeFile, readFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import test from 'node:test'
import {
  ErroPasta,
  caminhoDoFundo,
  excluirPersonagem,
  intervaloHttp,
  lerPersonagem,
  listarFundos,
  listarPersonagens,
  nomeDeArquivoSeguro,
  origemConfiavel,
  salvarPersonagem,
} from '@/lib/pastas'
import { createSpriteFile, serializeSpriteFile } from '@/lib/sprite-format'
import { makeDefaultProject } from '@/components/spriteforge/utils'

function spriteDeTeste(nome = 'Herói Teste'): string {
  const character = structuredClone(makeDefaultProject().characters[0])
  character.name = nome
  // as imagens padrão apontam para /assets/...; o validador só exige texto não vazio
  return serializeSpriteFile(createSpriteFile(character))
}

test('nomes de arquivo: bloqueia caminhos e extensões erradas', () => {
  assert.equal(nomeDeArquivoSeguro('heroi.sprite', ['.sprite']), 'heroi.sprite')
  assert.equal(nomeDeArquivoSeguro('Praia.MP4', ['.mp4']), 'Praia.MP4')
  for (const ruim of ['../x.sprite', 'a/b.sprite', 'a\\b.sprite', '.oculto.sprite', 'x.png', '', 'x.sprite\0']) {
    assert.equal(nomeDeArquivoSeguro(ruim, ['.sprite']), null, ruim)
  }
})

test('origem: só localhost e mesma origem', () => {
  assert.equal(origemConfiavel(null, 'localhost:3000'), true)
  assert.equal(origemConfiavel('http://localhost:3000', 'localhost:3000'), true)
  assert.equal(origemConfiavel('http://127.0.0.1:3000', 'localhost:3000'), false)
  assert.equal(origemConfiavel('https://site-mal.com', 'localhost:3000'), false)
  assert.equal(origemConfiavel(null, 'meu-pc.lan:3000'), false)
  assert.equal(origemConfiavel(null, 'meu-pc.lan:3000', true), true)
  assert.equal(origemConfiavel(null, null), false)
})

test('Range: início, fim, sufixo e inválidos', () => {
  assert.deepEqual(intervaloHttp(null, 100), null)
  assert.deepEqual(intervaloHttp('bytes=0-9', 100), { inicio: 0, fim: 9 })
  assert.deepEqual(intervaloHttp('bytes=90-', 100), { inicio: 90, fim: 99 })
  assert.deepEqual(intervaloHttp('bytes=-10', 100), { inicio: 90, fim: 99 })
  assert.deepEqual(intervaloHttp('bytes=50-500', 100), { inicio: 50, fim: 99 })
  assert.equal(intervaloHttp('bytes=100-', 100), 'invalido')
  assert.equal(intervaloHttp('bytes=9-1', 100), 'invalido')
  assert.equal(intervaloHttp('lixo', 100), 'invalido')
})

test('personagens: salva, lista, lê, recusa duplicado e exclui', async () => {
  const raiz = await mkdtemp(join(tmpdir(), 'sf-'))
  assert.deepEqual(await listarPersonagens(raiz), { sprites: [], erros: [] })

  const { arquivo } = await salvarPersonagem(spriteDeTeste(), { raiz })
  assert.equal(arquivo, 'heroiteste.sprite')
  await assert.rejects(() => salvarPersonagem(spriteDeTeste(), { raiz }), (e) => e instanceof ErroPasta && e.status === 409)
  await salvarPersonagem(spriteDeTeste(), { raiz, sobrescrever: true })
  await salvarPersonagem(spriteDeTeste(), { raiz, nome: 'outro.sprite' })

  await writeFile(join(raiz, 'personagens', 'quebrado.sprite'), '{ nao e json', 'utf8')
  const lista = await listarPersonagens(raiz)
  assert.deepEqual(lista.sprites.map((s) => s.file), ['heroiteste.sprite', 'outro.sprite'])
  assert.equal(lista.sprites[0].articulacoes, 13)
  assert.equal(lista.sprites[0].imagens, 14)
  assert.equal(lista.erros[0].file, 'quebrado.sprite')

  assert.ok((await lerPersonagem('outro.sprite', raiz))?.includes('spriteforge.sprite'))
  assert.equal(await lerPersonagem('../../etc/passwd', raiz), null)
  assert.equal(await excluirPersonagem('outro.sprite', raiz), true)
  assert.equal(await excluirPersonagem('outro.sprite', raiz), false)
  await assert.rejects(() => salvarPersonagem('{}', { raiz }), (e) => e instanceof ErroPasta && e.status === 422)
})

test('fundos: lista só vídeos e resolve caminho seguro', async () => {
  const raiz = await mkdtemp(join(tmpdir(), 'sf-'))
  await mkdir(join(raiz, 'fundos'))
  await writeFile(join(raiz, 'fundos', 'praia.mp4'), 'x')
  await writeFile(join(raiz, 'fundos', 'nota.txt'), 'x')
  assert.deepEqual((await listarFundos(raiz)).map((f) => [f.file, f.name, f.bytes]), [['praia.mp4', 'praia', 1]])
  assert.ok(caminhoDoFundo('praia.mp4', raiz))
  assert.equal(caminhoDoFundo('../praia.mp4', raiz), null)
  assert.equal(caminhoDoFundo('nota.txt', raiz), null)
  assert.equal(await readFile(caminhoDoFundo('praia.mp4', raiz)!, 'utf8'), 'x')
})
