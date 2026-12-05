import assert from 'node:assert/strict'
import test from 'node:test'

import { attachAsset, detachAsset, getWorldTransforms } from '@/components/spriteforge/rig'
import { cloneCharacter, makeDefaultProject } from '@/components/spriteforge/utils'
import {
  applySpriteAnimations,
  createSpriteFile,
  inferSpriteBindings,
  parseSpriteFile,
  retargetSpriteAnimations,
  serializeSpriteFile,
  validateSpriteFile,
} from '@/lib/sprite-format'

test('infere os vínculos semânticos do personagem padrão', () => {
  const character = makeDefaultProject().characters[0]
  const bindings = inferSpriteBindings(character)
  assert.equal(bindings.torso, 'tronco')
  assert.equal(bindings.head, 'cabeca')
  assert.equal(bindings.upperArmRight, 'braco_sup_d')
  assert.equal(bindings.upperArmLeft, 'braco_sup_e')
  assert.equal(bindings.footRight, 'sapato_d')
  assert.equal(bindings.footLeft, 'sapato_e')
})

test('valida e lê um .sprite serializado', () => {
  const sprite = createSpriteFile(makeDefaultProject().characters[0])
  const restored = parseSpriteFile(serializeSpriteFile(sprite))
  assert.equal(restored.format, 'spriteforge.sprite')
  assert.equal(restored.character.animations.length, 2)
  assert.deepEqual(validateSpriteFile(restored), [])
})

test('retargeting preserva os IDs e a pose base do personagem de destino', () => {
  const source = createSpriteFile(makeDefaultProject().characters[0])
  const targetCharacter = cloneCharacter(source.character)
  targetCharacter.name = 'Novo rig'
  targetCharacter.animations = [{
    ...targetCharacter.animations[0],
    frames: [{ ...targetCharacter.animations[0].frames[0] }],
  }]
  const target = createSpriteFile(targetCharacter)
  const [walk] = retargetSpriteAnimations(source, target, ['Caminhada'])
  const targetTorso = target.bindings.torso!
  const sourceTorso = source.bindings.torso!
  const expectedY = targetCharacter.animations[0].frames[0].transforms[targetTorso].y
    + source.character.animations[1].frames[0].transforms[sourceTorso].y
    - source.character.animations[0].frames[0].transforms[sourceTorso].y

  assert.equal(walk.frames.length, 8)
  assert.equal(walk.frames[0].transforms[targetTorso].y, expectedY)
  assert.equal(walk.frames[0].transforms[sourceTorso], undefined)
  assert.ok(Object.keys(walk.frames[0].transforms).every((id) => targetCharacter.assets.some((asset) => asset.id === id)))
})

test('aplicação substitui somente animações com o mesmo nome', () => {
  const source = createSpriteFile(makeDefaultProject().characters[0])
  const targetCharacter = cloneCharacter(source.character)
  targetCharacter.animations = targetCharacter.animations.slice(0, 1)
  const target = createSpriteFile(targetCharacter)
  const result = applySpriteAnimations(source, target, ['Caminhada'])
  assert.deepEqual(result.character.animations.map((animation) => animation.name), ['Idle', 'Caminhada'])
  assert.equal(target.character.animations.length, 1)
})

test('recusa retargeting quando não existe vínculo compartilhado', () => {
  const source = createSpriteFile(makeDefaultProject().characters[0])
  const targetCharacter = cloneCharacter(source.character)
  targetCharacter.assets = targetCharacter.assets.map((asset, index) => ({ ...asset, id: `peca_${index}`, name: `Peça ${index}` }))
  const target = createSpriteFile(targetCharacter, {})
  assert.throws(() => retargetSpriteAnimations(source, target), /não compartilham vínculos/)
})

test('reaplicar animações várias vezes não acumula deslocamento', () => {
  const source = createSpriteFile(makeDefaultProject().characters[0])
  const poses = (sprite: typeof source) =>
    sprite.character.animations.map((animation) => [animation.name, animation.frames.map((frame) => frame.transforms)])
  let target = source
  for (const name of ['Idle', 'Caminhada', 'Idle', 'Caminhada', 'Caminhada']) {
    target = applySpriteAnimations(source, target, [name])
  }
  assert.deepEqual(poses(target), poses(source))
})

test('arquivo antigo sem basePose fixa a pose na primeira aplicação', () => {
  const source = createSpriteFile(makeDefaultProject().characters[0])
  const old = createSpriteFile(makeDefaultProject().characters[0])
  delete old.character.basePose
  const result = applySpriteAnimations(source, old, ['Idle'])
  assert.deepEqual(result.character.basePose?.transforms, old.character.animations[0].frames[0].transforms)
})

test('conectar e soltar peças mantém a pose base sincronizada', () => {
  const character = makeDefaultProject().characters[0]
  const assembled = (c: typeof character) => getWorldTransforms(c, c.basePose!).cabeca
  const loose = detachAsset(character, 'cabeca')
  const again = attachAsset(loose, 'cabeca', 'tronco', loose.animations[0].frames[0])
  for (const next of [loose, again]) {
    assert.ok(Math.abs(assembled(next).x - assembled(character).x) < 0.001)
    assert.ok(Math.abs(assembled(next).y - assembled(character).y) < 0.001)
  }
})

test('variações: escolhe a imagem pelo frame e valida o limite de imagens por peça', async () => {
  const { getAssetImage, getAssetImages, MAX_ASSET_IMAGES } = await import('@/components/spriteforge/utils')
  const { drawSpritesheet } = await import('@/lib/render-spritesheet')
  const character = structuredClone(makeDefaultProject().characters[0])
  const mouth = character.assets[0]
  mouth.variants = [
    { id: 'v1', name: 'a', src: 'data:image/png;base64,AA==', width: 10, height: 6 },
    { id: 'v2', name: 'o', src: 'data:image/png;base64,BB==', width: 12, height: 8 },
  ]

  assert.equal(getAssetImages(mouth).length, 3)
  assert.equal(getAssetImage(mouth, 0).src, mouth.src)
  assert.equal(getAssetImage(mouth, 2).width, 12)
  assert.equal(getAssetImage(mouth, 99).src, mouth.src, 'variação inexistente cai na imagem principal')

  const animation = character.animations[0]
  animation.frames = animation.frames.slice(0, 1)
  animation.frames[0].transforms[mouth.id] = { ...animation.frames[0].transforms[mouth.id], variant: 2, visible: true }
  const drawn: Array<[string, number, number]> = []
  const context = {
    globalAlpha: 1, save() {}, restore() {}, beginPath() {}, rect() {}, clip() {}, translate() {}, rotate() {}, scale() {},
    drawImage(image: string, _x: number, _y: number, width: number, height: number) { drawn.push([image, width, height]) },
  }
  const images = character.assets.map((asset) => getAssetImages(asset).map((image) => image.src))
  drawSpritesheet(context, character, animation, images)
  const mouthDraw = drawn.find(([image]) => image === 'data:image/png;base64,BB==')
  assert.ok(mouthDraw, 'desenhou a variação 2')
  assert.deepEqual(mouthDraw.slice(1), [12, 8])

  const sprite = createSpriteFile(character)
  assert.deepEqual(validateSpriteFile(sprite), [])
  mouth.variants = Array.from({ length: MAX_ASSET_IMAGES }, (_, i) => ({ id: `x${i}`, name: 'x', src: 'data:,', width: 1, height: 1 }))
  assert.ok(validateSpriteFile(createSpriteFile(character)).some((message) => message.includes('variações inválidas')))
})
