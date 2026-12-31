import { flushPromises, mount, RouterLinkStub } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import MailingListUnita from '@/components/MailingListUnita.vue'
import MieMailingList from '@/components/MieMailingList.vue'
import ConfermaMailingListView from '@/views/ConfermaMailingListView.vue'
import MailingListPersoneView from '@/views/MailingListPersoneView.vue'
import MailingListView from '@/views/MailingListView.vue'

import { risposta } from './aiuti'

// The mailing lists as Google Groups (DEC-558).
type Chiamata = { url: string; metodo: string; corpo: unknown }
const opzioni = { global: { stubs: { RouterLink: RouterLinkStub } } }

function stubFetch(rispondi: (url: string, metodo: string) => unknown): Chiamata[] {
  const chiamate: Chiamata[] = []
  vi.stubGlobal(
    'fetch',
    vi.fn(async (url: string, o?: RequestInit) => {
      const metodo = o?.method ?? 'GET'
      if (metodo !== 'GET')
        chiamate.push({ url, metodo, corpo: JSON.parse((o?.body as string) ?? 'null') })
      return risposta(200, rispondi(url, metodo))
    }),
  )
  return chiamate
}
beforeEach(() => setActivePinia(createPinia()))
afterEach(() => vi.unstubAllGlobals())

const lista = (tipo: string, altro = {}) => ({
  id: null,
  tipo,
  nome: tipo,
  scelta: false,
  indirizzo: '',
  collegata: false,
  aggiornata_il: null,
  problema: '',
  da_riconfermare: false,
  membri: 0,
  senza_indirizzo: 0,
  rifiutati: 0,
  ...altro,
})
const GRUPPI = {
  configurato: true,
  dominio: 'esempio.it',
  proprietario: 'direzione@esempio.it',
  in_corso: false,
  prefissi: [
    {
      id: 1,
      ambito: 'UNITA',
      unita_id: 5,
      nome: 'Reparto Prova (E1)',
      prefisso: 'reparto',
      superato: false,
      liste: [
        lista('STAFF', { id: 9, scelta: true, indirizzo: 'reparto@esempio.it' }),
        lista('GENITORI'),
      ],
    },
  ],
}
const ANTEPRIMA = {
  indirizzo: 'reparto@esempio.it',
  nome: 'Staff',
  esiste: true,
  entrano: [{ nomi: ['Anna Capo'], indirizzo: 'anna@example.invalid', gestore: true }],
  escono: [{ indirizzo: 'vecchio@example.invalid', nomi: [], gruppo: false }],
  restano: [],
  senza_indirizzo: ['Ugo Senza'],
  usciti: [],
}

describe('Mailing list', () => {
  it('si scelgono i gruppi e si conferma solo dopo aver visto chi esce', async () => {
    const chiamate = stubFetch((url) => (url.includes('anteprima') ? ANTEPRIMA : GRUPPI))
    const w = mount(MailingListView, opzioni)
    await flushPromises()
    await w
      .findAll('button')
      .find((b) => b.text() === 'Cambia')!
      .trigger('click')
    expect(w.text()).toContain('reparto-genitori@esempio.it')
    await w.find('input[value="GENITORI"]').setValue(true)
    await w.find('[data-prefisso] form').trigger('submit')
    await flushPromises()
    expect(chiamate[0]).toEqual({
      url: '/api/v1/gruppi-google/prefissi',
      metodo: 'PUT',
      corpo: { ambito: 'UNITA', unita_id: 5, prefisso: 'reparto', liste: ['STAFF', 'GENITORI'] },
    })
    await w
      .findAll('button')
      .find((b) => b.text() === 'Guarda chi entra e chi esce')!
      .trigger('click')
    await flushPromises()
    const riquadro = w.find('[data-anteprima]')
    expect(riquadro.text()).toContain('vecchio@example.invalid')
    expect(riquadro.text()).toContain('Ugo Senza')
    const conferma = riquadro.findAll('button').find((b) => b.text() === 'Conferma')!
    expect(conferma.attributes('disabled')).toBeDefined()
    await riquadro.find('#anteprima-letto').setValue(true)
    await conferma.trigger('click')
    await flushPromises()
    expect(chiamate[1]!.corpo).toEqual({ escono: ['vecchio@example.invalid'] })
    w.unmount()
  })

  const PERSONA = {
    persona_id: 3,
    nome: 'Mario Genitore',
    chi: ['genitore'],
    indirizzo: 'mario@example.invalid',
    origine: 'APP',
    indirizzo_app: 'mario@example.invalid',
    riceve: true,
    in_attesa: '',
    modificata_da: '',
    modificata_il: null,
    liste: [
      {
        id: 9,
        nome: 'Genitori: Reparto',
        indirizzo: 'reparto-genitori@esempio.it',
        stato: 'USCITO',
        da_google: true,
        puo_uscire: true,
      },
    ],
  }

  it('chi è uscito si rimette solo dicendo che lo ha chiesto', async () => {
    const chiamate = stubFetch((_, metodo) => (metodo === 'GET' ? [PERSONA] : PERSONA))
    const w = mount(MailingListPersoneView, opzioni)
    await flushPromises()
    await w
      .findAll('button')
      .find((b) => b.text() === 'Rimetti nel gruppo')!
      .trigger('click')
    expect(chiamate).toEqual([])
    await w
      .findAll('button')
      .find((b) => b.text() === 'Sì, me lo ha chiesto')!
      .trigger('click')
    await flushPromises()
    expect(chiamate[0]).toEqual({
      url: '/api/v1/gruppi-google/persone/3/liste/9/rimetti',
      metodo: 'POST',
      corpo: { richiesto: true },
    })
    await w.find('#mlp-solo').setValue('senza')
    expect(w.text()).toContain('Nessuna persona.')
  })

  it('un indirizzo nuovo va scritto due volte', async () => {
    const mie = { ...PERSONA, puo_buonastrada: false }
    const chiamate = stubFetch(() => mie)
    const w = mount(MieMailingList, opzioni)
    await flushPromises()
    await w.find('#liste-indirizzo').setValue('nuova@example.invalid')
    await w.find('#liste-ripeti').setValue('nuva@example.invalid')
    await w.find('form').trigger('submit')
    expect(chiamate).toEqual([])
    expect(w.text()).toContain('non sono uguali')
    await w.find('#liste-ripeti').setValue('nuova@example.invalid')
    await w.find('form').trigger('submit')
    await flushPromises()
    expect(chiamate[0]!.corpo).toEqual({ indirizzo: 'nuova@example.invalid', riceve: true })
  })

  it('un indirizzo da confermare si vede e si può annullare', async () => {
    const mie = { ...PERSONA, in_attesa: 'nuova@example.invalid', puo_buonastrada: false }
    const chiamate = stubFetch((_, metodo) => (metodo === 'GET' ? mie : { ...mie, in_attesa: '' }))
    const w = mount(MieMailingList, opzioni)
    await flushPromises()
    const avviso = w.find('[data-in-attesa]')
    expect(avviso.text()).toContain('nuova@example.invalid è da confermare')
    await avviso.find('button').trigger('click')
    await flushPromises()
    expect(chiamate[0]).toMatchObject({ url: '/api/v1/io/gruppi-google/in-attesa' })
    expect(w.find('[data-in-attesa]').exists()).toBe(false)
  })

  it('la pagina del link conferma solo con il pulsante', async () => {
    const chiamate = stubFetch(() => null)
    const w = mount(ConfermaMailingListView, { props: { segreto: 'abc' }, ...opzioni })
    await flushPromises()
    expect(chiamate).toEqual([])
    await w.find('button').trigger('click')
    await flushPromises()
    expect(chiamate[0]).toEqual({
      url: '/api/v1/gruppi-google/indirizzo/conferma',
      metodo: 'POST',
      corpo: { segreto: 'abc' },
    })
    expect(w.text()).toContain('Indirizzo confermato')
  })

  it('lo staff vede chi non ha un’email', async () => {
    stubFetch(() => [
      {
        nome: 'Genitori: Reparto',
        indirizzo: 'reparto-genitori@esempio.it',
        attiva: true,
        senza_indirizzo: ['Ugo Senza'],
        rifiutati: [],
      },
    ])
    const w = mount(MailingListUnita, { props: { unita: 5 }, ...opzioni })
    await flushPromises()
    expect(w.find('a').attributes('href')).toBe('mailto:reparto-genitori@esempio.it')
    expect(w.text()).toContain('Ugo Senza')
  })
})
