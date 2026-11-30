import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, describe, expect, it, vi } from 'vitest'

import ImmagineTotem from '@/components/ImmagineTotem.vue'
import { CACHE_TOTEM, scaricaImmagineTotem, svuotaImmaginiTotem } from '@/pwa/totem'

// DEC-453: the image whole, tried again, kept on the device when approved.
const INTERA = new Uint8Array([0xff, 0xd8, 1, 2, 3, 0xff, 0xd9])
const TAGLIATA = new Uint8Array([0xff, 0xd8, 1, 2])
const jpeg = (byte: Uint8Array, status = 200) =>
  new Response(byte.slice(), { status, headers: { 'Content-Type': 'image/jpeg' } })
const subito = async () => {}

/** A minimal Cache Storage, enough for pwa/totem.ts. */
function cacheFinta() {
  const voci = new Map<string, ArrayBuffer>()
  const assoluto = (r: RequestInfo | URL) =>
    new URL(typeof r === 'string' ? r : r instanceof URL ? r.href : r.url, location.origin).href
  const cache = {
    match: async (r: RequestInfo) => {
      const b = voci.get(assoluto(r))
      return b ? new Response(b) : undefined
    },
    put: async (r: RequestInfo, risposta: Response) => {
      voci.set(assoluto(r), await risposta.arrayBuffer())
    },
    keys: async () => [...voci.keys()].map((u) => new Request(u)),
    delete: async (r: RequestInfo) => voci.delete(assoluto(r)),
  }
  const cancellate: string[] = []
  vi.stubGlobal('caches', {
    open: async () => cache,
    delete: async (nome: string) => {
      cancellate.push(nome)
      voci.clear()
      return true
    },
  })
  return { voci, cancellate }
}

afterEach(() => vi.unstubAllGlobals())

describe('scaricaImmagineTotem', () => {
  it('tries again when the image arrives cut, and keeps it once whole', async () => {
    const { voci } = cacheFinta()
    const risposte = [jpeg(TAGLIATA), jpeg(INTERA)]
    const fetch = vi.fn(async () => risposte.shift()!)
    vi.stubGlobal('fetch', fetch)
    const dati = await scaricaImmagineTotem('/api/v1/tribu/3/immagine?v=1', subito)
    expect(dati?.size).toBe(INTERA.length)
    expect(fetch).toHaveBeenCalledTimes(2)
    expect([...voci.keys()]).toEqual([`${location.origin}/api/v1/tribu/3/immagine?v=1`])
    // Next time from the device, no network.
    expect((await scaricaImmagineTotem('/api/v1/tribu/3/immagine?v=1', subito))?.size).toBe(7)
    expect(fetch).toHaveBeenCalledTimes(2)
  })

  it('gives up after four tries, and at once when the image is not there', async () => {
    cacheFinta()
    const fetch = vi.fn(async () => jpeg(TAGLIATA))
    vi.stubGlobal('fetch', fetch)
    expect(await scaricaImmagineTotem('/api/v1/tribu/3/immagine?v=1', subito)).toBeNull()
    expect(fetch).toHaveBeenCalledTimes(4)
    const mancante = vi.fn(async () => jpeg(TAGLIATA, 404))
    vi.stubGlobal('fetch', mancante)
    expect(await scaricaImmagineTotem('/api/v1/tribu/4/immagine?v=1', subito)).toBeNull()
    expect(mancante).toHaveBeenCalledTimes(1)
  })

  it('never keeps an image waiting for a capo; a new version replaces the old', async () => {
    const { voci } = cacheFinta()
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => jpeg(INTERA)),
    )
    await scaricaImmagineTotem('/api/v1/tribu/3/immagine?v=1&in_attesa=true', subito)
    expect(voci.size).toBe(0)
    await scaricaImmagineTotem('/api/v1/tribu/3/immagine?v=1', subito)
    await scaricaImmagineTotem('/api/v1/tribu/3/immagine?v=2', subito)
    expect([...voci.keys()]).toEqual([`${location.origin}/api/v1/tribu/3/immagine?v=2`])
  })

  it('goes with the device data', async () => {
    const { cancellate } = cacheFinta()
    await svuotaImmaginiTotem()
    expect(cancellate).toEqual([CACHE_TOTEM])
  })
})

describe('ImmagineTotem', () => {
  it('shows «Riprova» when every try failed, and the image after it', async () => {
    vi.useFakeTimers()
    let intera = false
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => jpeg(intera ? INTERA : TAGLIATA)),
    )
    vi.stubGlobal(
      'URL',
      Object.assign(URL, { createObjectURL: () => 'blob:prova', revokeObjectURL: () => {} }),
    )
    const immagine = mount(ImmagineTotem, {
      props: {
        src: '/api/v1/tribu/5/immagine?v=1',
        alt: 'Immagine di Lupo',
        width: 96,
        height: 96,
      },
    })
    await vi.runAllTimersAsync()
    await flushPromises()
    const riprova = immagine.get('button')
    expect(riprova.text()).toBe('Riprova')
    intera = true
    await riprova.trigger('click')
    await vi.runAllTimersAsync()
    await flushPromises()
    expect(immagine.get('img').attributes('src')).toBe('blob:prova')
    vi.useRealTimers()
  })
})
