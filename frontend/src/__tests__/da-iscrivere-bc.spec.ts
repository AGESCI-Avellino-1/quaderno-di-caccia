import { flushPromises, mount, RouterLinkStub } from '@vue/test-utils'
import { afterEach, describe, expect, it, vi } from 'vitest'

import type { DettaglioBC, EventoDaIscrivere, VoceDaIscrivere } from '@/api/qdc'
import DaIscrivereBC from '@/components/DaIscrivereBC.vue'
import DaIscrivereView from '@/views/DaIscrivereView.vue'

import { risposta } from './aiuti'

const DOMANI = new Date(Date.now() + 86_400_000).toISOString()

function voce(altro: Partial<VoceDaIscrivere> = {}): VoceDaIscrivere {
  return {
    id: 11,
    persona_id: 5,
    persona: 'Esploratrice Giulia',
    unita: 'Reparto Orsa Maggiore (E1)',
    e_capo: false,
    minorenne: true,
    codice_socio: '1000005',
    capo_unita_id: 7,
    capo_unita: 'Capo Anna',
    capo_unita_codice: '1000007',
    capi_unita: [{ id: 7, nome: 'Capo Anna' }],
    esito: '',
    esito_nome: '',
    esito_il: null,
    avvisi: [],
    ...altro,
  }
}

function dettaglio(altro: Partial<DettaglioBC> = {}): DettaglioBC {
  return {
    id: 3,
    fine: DOMANI,
    annullato: false,
    da_iscrivere: [],
    destinatari_promemoria: [],
    puo_gestire_da_iscrivere: true,
    ...altro,
  } as DettaglioBC
}

const candidati = [
  {
    id: 5,
    nome: 'Giulia',
    cognome: 'Esploratrice',
    unita: 'E1',
    e_capo: false,
    capi_unita: [{ id: 7, nome: 'Capo Anna' }],
  },
  {
    id: 6,
    nome: 'Luca',
    cognome: 'Lupetto',
    unita: 'L1',
    e_capo: false,
    capi_unita: [
      { id: 8, nome: 'Capo Bruno' },
      { id: 9, nome: 'Capo Carla' },
    ],
  },
  { id: 8, nome: 'Bruno', cognome: 'Capo', unita: 'Co.Ca.', e_capo: true, capi_unita: [] },
  { id: 10, nome: 'Sara', cognome: 'Senza', unita: 'L2', e_capo: false, capi_unita: [] },
]

interface Chiamata {
  url: string
  metodo: string
  corpo: unknown
}

/** Answers by «METHOD path»; every call is noted. */
function server(risposte: Record<string, unknown>): Chiamata[] {
  const chiamate: Chiamata[] = []
  vi.stubGlobal(
    'fetch',
    vi.fn(async (url: string, opzioni?: RequestInit) => {
      const metodo = opzioni?.method ?? 'GET'
      const corpo = opzioni?.body ? JSON.parse(String(opzioni.body)) : undefined
      chiamate.push({ url, metodo, corpo })
      if (metodo === 'DELETE') return new Response(null, { status: 204 })
      const chiave = `${metodo} ${url.replace('/api/v1', '')}`
      return chiave in risposte
        ? risposta(200, risposte[chiave])
        : risposta(404, { detail: `Non previsto: ${chiave}` })
    }),
  )
  return chiamate
}

const bottone = (pagina: ReturnType<typeof mount>, testo: string) =>
  pagina.findAll('button').find((b) => b.text() === testo)!

async function scegli(pagina: ReturnType<typeof mount>, nome: string) {
  await pagina
    .findAll('[role="option"]')
    .find((o) => o.text().includes(nome))!
    .trigger('mousedown')
}

afterEach(() => vi.unstubAllGlobals())

describe('DaIscrivereBC', () => {
  it('adds several people, each with the capo unità; the only one is already chosen', async () => {
    const nuovo = dettaglio({ da_iscrivere: [voce()] })
    const chiamate = server({
      'GET /buonacaccia/eventi/3/da-iscrivere/candidati': candidati,
      'POST /buonacaccia/eventi/3/da-iscrivere': nuovo,
    })
    const pagina = mount(DaIscrivereBC, { props: { dettaglio: dettaglio() } })
    await bottone(pagina, 'Aggiungi da iscrivere').trigger('click')
    await flushPromises()
    await scegli(pagina, 'Esploratrice')
    await scegli(pagina, 'Lupetto')
    await scegli(pagina, 'Capo Bruno')
    await flushPromises()

    expect((pagina.find('#capo-di-5').element as HTMLSelectElement).value).toBe('7')
    expect((pagina.find('#capo-di-6').element as HTMLSelectElement).selectedIndex).toBe(0)
    // A capo needs no capo unità.
    expect(pagina.find('#capo-di-8').exists()).toBe(false)

    await pagina.find('#capo-di-6').setValue(9)
    await pagina.find('form').trigger('submit')
    await flushPromises()
    expect(chiamate.at(-1)!.corpo).toEqual({
      persone: [
        { persona_id: 5, capo_unita_id: 7 },
        { persona_id: 6, capo_unita_id: 9 },
        { persona_id: 8, capo_unita_id: null },
      ],
    })
    expect(pagina.emitted('aggiornato')).toEqual([[nuovo]])
    expect(pagina.find('form').exists()).toBe(false)
  })

  it('says why someone cannot be added, only when looked for', async () => {
    server({
      'GET /buonacaccia/eventi/3/da-iscrivere/candidati': candidati,
      'GET /buonacaccia/eventi/3/da-iscrivere/esclusi': [
        {
          id: 20,
          nome: 'Tina',
          cognome: 'Tirocinante',
          unita: 'Co.Ca.',
          motivo: 'ha il livello di formazione 1, il minimo è 2.',
        },
      ],
    })
    const pagina = mount(DaIscrivereBC, {
      props: { dettaglio: dettaglio() },
      global: { stubs: { RouterLink: RouterLinkStub } },
    })
    await bottone(pagina, 'Aggiungi da iscrivere').trigger('click')
    await flushPromises()
    const campo = pagina.get('#da-iscrivere-chi')
    await campo.trigger('focus')
    expect(pagina.text()).not.toContain('Tirocinante')
    await campo.setValue('tiroc')
    expect(pagina.text()).not.toContain('Nessuno con questo nome')
    expect(pagina.get('[role="option"]').attributes('aria-disabled')).toBe('true')
    await campo.trigger('keydown', { key: 'Enter' })
    expect(pagina.get('[role="status"]').text()).toContain(
      'Tirocinante Tina non si può aggiungere: ha il livello di formazione 1, il minimo è 2.',
    )
    expect(pagina.getComponent(RouterLinkStub).props('to')).toEqual({
      name: 'persona',
      params: { id: 20 },
    })
    // Someone else chosen: the notice goes, and nobody excluded is in.
    await campo.setValue('')
    await scegli(pagina, 'Capo Bruno')
    expect(pagina.find('[role="status"]').exists()).toBe(false)
    expect(pagina.text()).not.toContain('Togli Tirocinante')
  })

  it('stops who belongs to a unit without a capo unità in office', async () => {
    server({ 'GET /buonacaccia/eventi/3/da-iscrivere/candidati': candidati })
    const pagina = mount(DaIscrivereBC, { props: { dettaglio: dettaglio() } })
    await bottone(pagina, 'Aggiungi da iscrivere').trigger('click')
    await flushPromises()
    await scegli(pagina, 'Senza')
    await flushPromises()
    expect(pagina.text()).toContain('non ha capi unità in carica')
    expect(bottone(pagina, 'Aggiungi').attributes('disabled')).toBeDefined()
  })

  it('shows the error of the server and keeps the choices', async () => {
    server({ 'GET /buonacaccia/eventi/3/da-iscrivere/candidati': candidati })
    const pagina = mount(DaIscrivereBC, { props: { dettaglio: dettaglio() } })
    await bottone(pagina, 'Aggiungi da iscrivere').trigger('click')
    await flushPromises()
    await scegli(pagina, 'Esploratrice')
    await pagina.find('form').trigger('submit')
    await flushPromises()
    expect(pagina.find('[role="alert"]').text()).toContain('Non previsto')
    expect(pagina.emitted('aggiornato')).toBeUndefined()
    expect(pagina.find('#capo-di-5').exists()).toBe(true)
  })

  it('records how it went, saying that the family of a minor is told', async () => {
    const chiamate = server({ 'POST /buonacaccia/da-iscrivere/11/esito': dettaglio() })
    const pagina = mount(DaIscrivereBC, {
      props: { dettaglio: dettaglio({ da_iscrivere: [voce()] }) },
    })
    await bottone(pagina, "Inserisci l'esito").trigger('click')
    expect(pagina.text()).toContain('avvisa subito la famiglia')
    await pagina.find('#esito-11').setValue('NON_AMMESSO')
    expect(pagina.text()).not.toContain('avvisa subito la famiglia')
    await pagina.find('#esito-11').setValue('IN_ATTESA')
    await pagina.find('#esito-il-11').setValue('2026-11-02')
    await pagina.find('form').trigger('submit')
    await flushPromises()
    expect(chiamate.at(-1)!.corpo).toEqual({ esito: 'IN_ATTESA', il: '2026-11-02', nota: '' })
    expect(pagina.emitted('aggiornato')).toHaveLength(1)
  })

  it('an adult on the waiting list may change outcome, never be taken away', async () => {
    const adulto = voce({
      minorenne: false,
      e_capo: true,
      esito: 'IN_ATTESA',
      esito_nome: "In lista d'attesa",
      esito_il: '2026-11-02',
    })
    server({})
    const pagina = mount(DaIscrivereBC, {
      props: { dettaglio: dettaglio({ da_iscrivere: [adulto] }) },
    })
    expect(pagina.text()).toContain("In lista d'attesa")
    expect(bottone(pagina, 'Togli')).toBeUndefined()
    await bottone(pagina, "Cambia l'esito").trigger('click')
    expect((pagina.find('#esito-11').element as HTMLSelectElement).value).toBe('IN_ATTESA')
    expect(pagina.text()).not.toContain('avvisa subito la famiglia')
  })

  it('takes away who is still to be registered', async () => {
    const chiamate = server({ 'GET /buonacaccia/eventi/3': dettaglio() })
    const pagina = mount(DaIscrivereBC, {
      props: { dettaglio: dettaglio({ da_iscrivere: [voce()] }) },
    })
    await bottone(pagina, 'Togli').trigger('click')
    await flushPromises()
    expect(chiamate.map((c) => c.metodo)).toEqual(['DELETE', 'GET'])
    expect(pagina.emitted('aggiornato')).toHaveLength(1)
  })

  it('replaces a capo unità no longer in office', async () => {
    const chiamate = server({ 'PUT /buonacaccia/da-iscrivere/11': dettaglio() })
    const pagina = mount(DaIscrivereBC, {
      props: {
        dettaglio: dettaglio({
          da_iscrivere: [
            voce({
              capo_unita_id: 99,
              avvisi: ['Il capo unità indicato non è più in carica.'],
            }),
          ],
        }),
      },
    })
    expect(pagina.text()).toContain('non è più in carica')
    await pagina.find('#cambia-capo-11').setValue(7)
    await flushPromises()
    expect(chiamate.at(-1)!.corpo).toEqual({ capo_unita_id: 7 })
  })

  it('chooses which other capi get the reminder', async () => {
    const chiamate = server({
      'GET /capi': [
        { id: 7, nome: 'Anna', cognome: 'Capo', unita: 'E1' },
        { id: 8, nome: 'Bruno', cognome: 'Capo', unita: 'L1' },
      ],
      'PUT /buonacaccia/eventi/3/destinatari-promemoria': dettaglio(),
    })
    const pagina = mount(DaIscrivereBC, {
      props: {
        dettaglio: dettaglio({
          destinatari_promemoria: [{ id: 7, nome: 'Anna', cognome: 'Capo', unita: 'E1' }],
        }),
      },
    })
    expect(pagina.text()).toContain('Lo ricevono anche: Capo Anna')
    await bottone(pagina, 'Scegli a chi mandarlo').trigger('click')
    await flushPromises()
    await scegli(pagina, 'Capo Bruno')
    await pagina.find('form').trigger('submit')
    await flushPromises()
    expect(chiamate.at(-1)!.corpo).toEqual({ persone: [7, 8] })
  })

  it('nobody is added to an event that is over', () => {
    const pagina = mount(DaIscrivereBC, {
      props: { dettaglio: dettaglio({ fine: '2020-01-01T10:00:00Z' }) },
    })
    expect(bottone(pagina, 'Aggiungi da iscrivere')).toBeUndefined()
    expect(bottone(pagina, 'Scegli a chi mandarlo')).toBeUndefined()
  })
})

describe('Events nobody goes to and problems', () => {
  it('a problem needs its note; the person stays to be registered', async () => {
    const nota = 'Il sito non riconosce il codice: abbiamo scritto alla segreteria.'
    const con = voce({ esito: 'PROBLEMI', esito_nome: "Problemi con l'iscrizione", nota })
    const chiamate = server({
      'POST /buonacaccia/da-iscrivere/11/esito': dettaglio({ da_iscrivere: [con] }),
    })
    const pagina = mount(DaIscrivereBC, {
      props: { dettaglio: dettaglio({ da_iscrivere: [voce()] }) },
    })
    await bottone(pagina, "Inserisci l'esito").trigger('click')
    expect(pagina.find('#esito-nota-11').exists()).toBe(false)
    await pagina.find('form select').setValue('PROBLEMI')
    expect(pagina.find('#esito-nota-11').attributes('required')).toBeDefined()
    expect(pagina.text()).not.toContain('famiglia riceve')
    await pagina.find('#esito-nota-11').setValue(nota)
    await pagina.find('form').trigger('submit')
    await flushPromises()
    expect(chiamate.at(-1)!.corpo).toMatchObject({ esito: 'PROBLEMI', nota })
    await pagina.setProps({ dettaglio: dettaglio({ da_iscrivere: [con] }) })
    expect(pagina.text()).toContain("Problemi con l'iscrizione")
    expect(pagina.text()).toContain(nota)
    expect(bottone(pagina, 'Togli')).toBeDefined()
  })

  it('archives by hand and puts back', async () => {
    const chiamate = server({
      'POST /buonacaccia/eventi/3/archivia': dettaglio({ archiviato: true }),
      'POST /buonacaccia/eventi/3/rimetti': dettaglio(),
    })
    const pagina = mount(DaIscrivereBC, {
      props: { dettaglio: dettaglio({ puo_archiviare: true }) },
    })
    await bottone(pagina, "Archivia l'evento").trigger('click')
    await flushPromises()
    await pagina.setProps({ dettaglio: dettaglio({ archiviato: true }) })
    expect(pagina.text()).toContain("L'evento è archiviato")
    await bottone(pagina, 'Rimetti nel calendario').trigger('click')
    await flushPromises()
    expect(chiamate.map((c) => c.url.split('/').at(-1))).toEqual(['archivia', 'rimetti'])
    await pagina.setProps({ dettaglio: dettaglio() })
    expect(bottone(pagina, "Archivia l'evento")).toBeUndefined()
  })
})

describe('DaIscrivereView', () => {
  const evento: EventoDaIscrivere = {
    id: 3,
    titolo: 'Campetto di pionieristica',
    inizio: '2027-04-10T09:00:00+02:00',
    fine: '2027-04-12T16:00:00+02:00',
    luogo: 'Bracciano',
    tipologia: 'Campo di competenza',
    link: 'https://buonacaccia.example.invalid/event.aspx?e=1',
    apertura_iscrizioni: '2027-01-15',
    chiusura_iscrizioni: '2027-02-15',
    avvisi: ['Sono più dei posti per unità.'],
    persone: [voce(), voce({ id: 12, persona: 'Senza Codice', codice_socio: '' })],
  }
  const monta = () => mount(DaIscrivereView, { global: { stubs: { RouterLink: RouterLinkStub } } })

  it('lists events and people with the codes, the warnings and the PDFs', async () => {
    server({ 'GET /buonacaccia/da-iscrivere': [evento] })
    const pagina = monta()
    await flushPromises()
    const testo = pagina.text()
    expect(testo).toContain('Campetto di pionieristica')
    expect(testo).toContain('15/01/2027, ore 9:00')
    expect(testo).toContain('Sono più dei posti per unità.')
    expect(testo).toContain('1000005')
    expect(testo).toContain('1000007')
    expect(testo).toContain('Codice socio: manca')
    expect(pagina.findAll('a[download]').map((a) => a.attributes('href'))).toEqual([
      '/api/v1/buonacaccia/da-iscrivere.pdf',
      '/api/v1/buonacaccia/da-iscrivere.pdf?evento=3',
    ])
    expect(pagina.find('a[target="_blank"]').attributes('href')).toBe(evento.link)
  })

  it('reads the list again after an outcome', async () => {
    const chiamate = server({
      'GET /buonacaccia/da-iscrivere': [evento],
      'POST /buonacaccia/da-iscrivere/11/esito': dettaglio(),
    })
    const pagina = monta()
    await flushPromises()
    await bottone(pagina, "Inserisci l'esito").trigger('click')
    await pagina.find('form').trigger('submit')
    await flushPromises()
    expect(chiamate.map((c) => c.metodo)).toEqual(['GET', 'POST', 'GET'])
    expect(chiamate[1]!.corpo).toEqual({
      esito: 'AMMESSO',
      il: new Date().toLocaleDateString('sv'),
      nota: '',
    })
    expect(pagina.find('form').exists()).toBe(false)
  })

  it('with nobody to register there is no PDF', async () => {
    server({ 'GET /buonacaccia/da-iscrivere': [] })
    const pagina = monta()
    await flushPromises()
    expect(pagina.text()).toContain('Nessuno da iscrivere.')
    expect(pagina.find('a[download]').exists()).toBe(false)
  })
})
