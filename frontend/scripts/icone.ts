/**
 * The app's icons from one logo (DEC-294): favicons, the iPhone icon, the PWA icons
 * (also "maskable") and the logo of the top bar and of the error pages, which use
 * `icons/icon-192.png`.
 *
 * The icons in `public/` are the AGESCI ones, from `resources/AGESCI.svg`: regenerate
 * them with `node scripts/icone.ts`. A group's own logo (`QDC_LOGO` in `.env`) is
 * applied by `vite.config.ts` to a copy of `public/`, never to the files in git.
 *
 *   node scripts/icone.ts [logo] [cartella]   # SVG or PNG; default the AGESCI logo, public/
 */
import { mkdir, writeFile } from 'node:fs/promises'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

import sharp from 'sharp'

export const RADICE = join(dirname(fileURLToPath(import.meta.url)), '..', '..')
export const LOGO_AGESCI = join(RADICE, 'resources', 'AGESCI.svg')

const BIANCO = { r: 255, g: 255, b: 255 }

/**
 * File, side in pixels, empty margin on each side as a fraction of the side, whether the white
 * around the logo is cut first. The Mac's Dock draws a web app's icon inside a frame of its own:
 * with the white of the logo and a wide margin it looked small (DEC-294, issue #163).
 */
const ICONE: [string, number, number, boolean][] = [
  ['favicon-16x16.png', 16, 0.03, true],
  ['favicon-32x32.png', 32, 0.03, true],
  ['apple-touch-icon.png', 180, 0.03, true],
  ['icons/icon-192.png', 192, 0.03, true],
  ['icons/icon-512.png', 512, 0.03, true],
  // Android may cut a maskable icon to a circle: the logo stays in the safe zone, as before.
  // 192 pixels, smaller than the icon above: Safari on the Mac takes a maskable icon for the
  // Dock when it is at least as big as the plain one, and its logo looked small (issue #163).
  ['icons/icon-192-maskable.png', 192, 0.2, false],
]

/** The logo on white, without the white (or transparent) border around it. */
async function senzaBordo(logo: Buffer): Promise<Buffer> {
  // A high density renders an SVG sharp at any size; a PNG ignores it.
  const intero = await sharp(logo, { density: 1200 })
    .flatten({ background: BIANCO })
    .png()
    .toBuffer()
  try {
    return await sharp(intero).trim({ background: BIANCO, threshold: 10 }).png().toBuffer()
  } catch {
    return intero // all white: nothing to cut
  }
}

/** The logo centred on a white square: icons are opaque (the iPhone wants it). */
async function icona(logo: Buffer, lato: number, margine: number): Promise<Buffer> {
  const interno = Math.round(lato * (1 - 2 * margine))
  const disegno = await sharp(logo, { density: 1200 })
    .resize(interno, interno, { fit: 'contain', background: { ...BIANCO, alpha: 1 } })
    .flatten({ background: BIANCO })
    .png()
    .toBuffer()
  return sharp({ create: { width: lato, height: lato, channels: 3, background: BIANCO } })
    .composite([{ input: disegno, gravity: 'centre' }])
    .removeAlpha()
    .png()
    .toBuffer()
}

export async function generaIcone(logo: Buffer, cartella: string): Promise<void> {
  const ritagliato = await senzaBordo(logo)
  for (const [file, lato, margine, ritaglia] of ICONE) {
    const destinazione = join(cartella, file)
    await mkdir(dirname(destinazione), { recursive: true })
    await writeFile(destinazione, await icona(ritaglia ? ritagliato : logo, lato, margine))
  }
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const { readFile } = await import('node:fs/promises')
  const logo = process.argv[2] ?? LOGO_AGESCI
  const cartella = process.argv[3] ?? join(RADICE, 'frontend', 'public')
  await generaIcone(await readFile(logo), cartella)
  console.log(`Icone create in ${cartella} dal logo ${logo}.`)
}
