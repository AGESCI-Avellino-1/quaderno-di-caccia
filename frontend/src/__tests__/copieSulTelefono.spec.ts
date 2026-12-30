import { flushPromises, mount, RouterLinkStub } from '@vue/test-utils'
import Dexie from 'dexie'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { allauth } from '@/api/allauth'
import { api, type Campo, type PersonaDettaglio, type Profilo, type Sanitarie } from '@/api/qdc'
import { leggiDallaCache, salvaInCache } from '@/offline/cache'
import { cancellaTutto, DatabaseQdc, db } from '@/offline/db'
import { accoda } from '@/offline/outbox'
import * as cassaforte from '@/sicurezza/cassaforte'
import { impostaImpersonazione } from '@/sicurezza/impersonazione'
import { useSessioneStore } from '@/stores/sessione'
import CampoView from '@/views/CampoView.vue'
import PersonaView from '@/views/PersonaView.vue'
import SanitarieView from '@/views/SanitarieView.vue'

import { cassaforteSbloccata } from './aiuti'

vi.mock('vue-router', async (originale) => ({
  ...(await originale<typeof import('vue-router')>()),
  useRoute: () => ({ query: { unita: '3' } }),
  useRouter: () => ({ push: vi.fn(), replace: vi.fn() }),
}))

// What stays on the phone, and when it goes (DEC-594).
const EMAIL = 'capo@example.invalid'
const profilo = (impronta: string, altro: Partial<Profilo> = {}) =>
  ({ email: EMAIL, branca: 'eg', capo: true, impronta_permessi: impronta, ...altro }) as Profilo

beforeEach(async () => {
  setActivePinia(createPinia())
  cassaforte.usaDatabase(db)
  await cancellaTutto()
  await cassaforte.inizializza()
  await cassaforteSbloccata(EMAIL)
  vi.spyOn(allauth, 'sessione').mockResolvedValue({
    meta: { is_authenticated: true },
  } as Awaited<ReturnType<typeof allauth.sessione>>)
})

afterEach(async () => {
  impostaImpersonazione(false)
  vi.restoreAllMocks()
  await cancellaTutto()
})

async function conCopie(impronta?: string) {
  await salvaInCache('profilo', profilo(impronta as string))
  await salvaInCache('campo:3', { unita: 'Reparto' })
  await accoda({ metodo: 'PUT', percorso: '/api/v1/prova', corpo: {}, descrizione: 'Prova' })
}

describe('i permessi cambiano', () => {
  it('le copie se ne vanno, le modifiche non inviate restano', async () => {
    await conCopie('prima')
    vi.spyOn(api, 'profilo').mockResolvedValue(profilo('dopo'))
    const sessione = useSessioneStore()
    await sessione.carica()
    expect(sessione.profilo?.impronta_permessi).toBe('dopo')
    expect(await db.cache.get('campo:3')).toBeUndefined()
    expect(await db.coda.count()).toBe(1)
    // The new profile is kept with its fingerprint: next time nothing goes.
    await salvaInCache('campo:3', { unita: 'Reparto' })
    await sessione.carica()
    expect(await leggiDallaCache('campo:3')).not.toBeNull()
  })

  it('le copie di una versione che non aveva l’impronta se ne vanno', async () => {
    await conCopie()
    vi.spyOn(api, 'profilo').mockResolvedValue(profilo('dopo'))
    await useSessioneStore().carica()
    expect(await db.cache.get('campo:3')).toBeUndefined()
    expect(await db.coda.count()).toBe(1)
  })

  it('senza rete, o al posto di un’altra persona, restano', async () => {
    await conCopie('prima')
    vi.spyOn(api, 'profilo').mockRejectedValueOnce(new TypeError('Failed to fetch'))
    await useSessioneStore().carica()
    expect(await db.cache.get('campo:3')).toBeDefined()
    vi.spyOn(api, 'profilo').mockResolvedValue(
      profilo('di un altro', { impersonazione: { impersonato: 'Mario' } } as Partial<Profilo>),
    )
    await useSessioneStore().carica()
    expect(await db.cache.get('campo:3')).toBeDefined()
  })
})

describe('la scheda sanitaria completa', () => {
  it('le copie già sul telefono se ne vanno aprendo la nuova versione', async () => {
    const nome = `vecchia-${crypto.randomUUID()}`
    const vecchia = new Dexie(nome)
    vecchia.version(2).stores({
      coda: '++id, &chiave, stato',
      cache: 'chiave',
      protezione: 'id',
      meta: 'chiave',
    })
    await vecchia.table('cache').bulkPut([{ chiave: 'sanitarie:4' }, { chiave: 'campo:3' }])
    await vecchia.table('coda').add({ chiave: 'x', stato: 'in_attesa' })
    vecchia.close()
    const nuova = new DatabaseQdc(nome)
    expect(await nuova.cache.toCollection().primaryKeys()).toEqual(['campo:3'])
    expect(await nuova.coda.count()).toBe(1)
    await nuova.delete()
  })

  it('letta nella scheda della persona non resta sul telefono; senza rete lo dice', async () => {
    const giulia = {
      id: 4,
      nome: 'Giulia',
      cognome: 'X',
      unita: [],
      genitori: [],
      figli: [],
      fratelli: [],
      tutori: [],
    } as unknown as PersonaDettaglio
    vi.spyOn(api, 'persona').mockResolvedValue(giulia)
    const lettura = vi.spyOn(api, 'sanitarie').mockResolvedValue({
      compilate: true,
    } as unknown as Sanitarie)
    const opzioni = {
      props: { id: 4 },
      shallow: true,
      global: {
        renderStubDefaultSlot: true,
        stubs: { RouterLink: RouterLinkStub, GruppoPagina: { template: '<div><slot /></div>' } },
      },
    }
    const pagina = mount(PersonaView, opzioni)
    await vi.waitFor(() =>
      expect(pagina.findComponent({ name: 'SchedaSanitaria' }).exists()).toBe(true),
    )
    expect(await db.cache.toCollection().primaryKeys()).toEqual(['persona:4'])
    pagina.unmount()
    lettura.mockRejectedValue(new TypeError('Failed to fetch'))
    const senzaRete = mount(PersonaView, opzioni)
    await vi.waitFor(() => expect(senzaRete.text()).toContain('si apre solo con la rete'))
  })

  it('aperta per modificarla non resta sul telefono', async () => {
    vi.spyOn(api, 'persona').mockResolvedValue({ nome: 'Giulia', cognome: 'X' } as PersonaDettaglio)
    vi.spyOn(api, 'sanitarie').mockResolvedValue({
      puo_modificare: true,
      allergie: [],
      farmaci: [],
    } as unknown as Sanitarie)
    const pagina = mount(SanitarieView, {
      props: { id: 4 },
      global: { stubs: { RouterLink: RouterLinkStub } },
    })
    await vi.waitFor(() => expect(pagina.find('form').exists()).toBe(true))
    await flushPromises()
    const chiavi = await db.cache.toCollection().primaryKeys()
    expect(chiavi.some((c) => String(c).startsWith('sanitarie'))).toBe(false)
  })
})

describe('Al campo', () => {
  it('la scheda di un altro capo è riservata, non da compilare', async () => {
    const vuote = { compilate: false, allergie: [], farmaci: [], esigenze_alimentari: '' }
    const campo = {
      unita: 'Comunità capi',
      scaricato_il: new Date().toISOString(),
      persone: [
        {
          id: 1,
          nome: 'Carlo',
          cognome: 'Collega',
          data_nascita: null,
          contatti: [{ nome: 'Carlo', relazione: 'sé', cellulare: '3331112222' }],
          sanitarie: vuote,
          sanitarie_riservate: true,
        },
      ],
    } as unknown as Campo
    await salvaInCache('campo:3', campo)
    vi.spyOn(api, 'unita').mockResolvedValue([])
    const pagina = mount(CampoView, { global: { stubs: { RouterLink: RouterLinkStub } } })
    await vi.waitFor(() => expect(pagina.text()).toContain('Collega Carlo'))
    expect(pagina.text()).toContain('Scheda sanitaria riservata')
    expect(pagina.text()).not.toContain('non ancora compilati')
    expect(pagina.text()).not.toContain('senza farmaci e allergie compilati')
    expect(pagina.text()).toContain('333')
  })
})
