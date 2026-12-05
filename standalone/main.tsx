import { createRoot } from 'react-dom/client'
import { SpriteForgeEditor } from '../components/spriteforge/spriteforge-editor'
import hero from '../public/assets/hero.png'
import cape from '../public/assets/cape.png'
import shadow from '../public/assets/shadow.png'
import background from '../public/assets/background.png'
import antebraco_d from '../public/assets/parts/antebraco_d.png'
import antebraco_e from '../public/assets/parts/antebraco_e.png'
import braco_sup_d from '../public/assets/parts/braco_sup_d.png'
import braco_sup_e from '../public/assets/parts/braco_sup_e.png'
import cabeca from '../public/assets/parts/cabeca.png'
import canela_d from '../public/assets/parts/canela_d.png'
import canela_e from '../public/assets/parts/canela_e.png'
import coxa_d from '../public/assets/parts/coxa_d.png'
import coxa_e from '../public/assets/parts/coxa_e.png'
import mao_d from '../public/assets/parts/mao_d.png'
import mao_e from '../public/assets/parts/mao_e.png'
import sapato_d from '../public/assets/parts/sapato_d.png'
import sapato_e from '../public/assets/parts/sapato_e.png'
import tronco from '../public/assets/parts/tronco.png'

// O Next tipa imports de imagem como StaticImageData; o esbuild do standalone entrega uma data URL.
const assetUrl = (asset: string | { src: string }): string => typeof asset === 'string' ? asset : asset.src

// utils.ts procura as imagens aqui antes de cair em /assets/... (que não existe fora do servidor).
;(window as unknown as { __SPRITEFORGE_ASSETS__: Record<string, string> }).__SPRITEFORGE_ASSETS__ = {
  hero: assetUrl(hero),
  cape: assetUrl(cape),
  shadow: assetUrl(shadow),
  background: assetUrl(background),
  antebraco_d: assetUrl(antebraco_d),
  antebraco_e: assetUrl(antebraco_e),
  braco_sup_d: assetUrl(braco_sup_d),
  braco_sup_e: assetUrl(braco_sup_e),
  cabeca: assetUrl(cabeca),
  canela_d: assetUrl(canela_d),
  canela_e: assetUrl(canela_e),
  coxa_d: assetUrl(coxa_d),
  coxa_e: assetUrl(coxa_e),
  mao_d: assetUrl(mao_d),
  mao_e: assetUrl(mao_e),
  sapato_d: assetUrl(sapato_d),
  sapato_e: assetUrl(sapato_e),
  tronco: assetUrl(tronco),
}

createRoot(document.getElementById('root')!).render(<SpriteForgeEditor />)
