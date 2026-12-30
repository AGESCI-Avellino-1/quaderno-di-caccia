import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import EventoView from '@/views/EventoView.vue'
import PassaggiView from '@/views/PassaggiView.vue'
import SentieroView from '@/views/SentieroView.vue'

import { risposta } from './aiuti'

vi.mock('@/components/VerbaliCollegati.vue', () => ({ default: { render: () => null } }))
vi.mock('@/components/VerbaleRiunione.vue', () => ({ default: { render: () => null } }))
vi.mock('@/components/EventoBC.vue', () => ({ default: { render: () => null } }))
vi.mock('vue-router', async (originale) => {
  const pagina = { query: {}, params: {}, hash: '' }
  const router = { push: vi.fn(), replace: vi.fn(), beforeEach: () => () => {} }
  return {
    ...(await originale<typeof import('vue-router')>()),
    useRoute: () => pagina,
    useRouter: () => router,
  }
})

const stubs = { RouterLink: { template: '<a><slot /></a>' } }

let pinia: ReturnType<typeof createPinia>
beforeEach(() => {
  pinia = createPinia()
  setActivePinia(pinia)
})
afterEach(() => vi.unstubAllGlobals())

function scheda(ridotta: boolean) {
  return {
    persona_id: 7,
    persona: 'Giulia Esploratrice',
    ridotta,
    periodi: [
      {
        id: 1,
        branca: 'EG',
        branca_nome: 'E/G',
        inizio: { data: '2026-01-10', precisione: 'GIORNO' },
        fine: null,
        motivo_fine: '',
        attivo: true,
        passaggio: ridotta
          ? null
          : {
              id: 1,
              data: '2026-01-10',
              da: 'Branco',
              a: 'Reparto',
              data_cerimonia: null,
              sintesi: null,
            },
        promessa: null,
        promessa_da_comunicare: false,
        tappe: [],
        firma_carta: null,
        carta_firmata: null,
        conclusione: null,
      },
    ],
    mete: [],
    impegni: [],
    competenze: [],
    distintivi: [],
    posti_azione: [],
    punti_strada: [],
    piccole_orme: [],
    stagioni: [],
    sedi: [],
    tipi_conclusione: [],
    ambiente: null,
    carta_clan_unita: null,
    puo_gestire: false,
    puo_proporre: false,
    puo_proporre_verifica: true,
    puo_proporre_competenza: false,
    puo_scrivere_voce: false,
    segnala: false,
  }
}

async function sentiero(ridotta: boolean) {
  vi.stubGlobal(
    'fetch',
    vi.fn(async (url: string) =>
      String(url).endsWith('/progressione')
        ? risposta(200, scheda(ridotta))
        : risposta(404, { detail: 'Non trovato' }),
    ),
  )
  const pagina = mount(SentieroView, { props: { id: 7 }, global: { stubs, plugins: [pinia] } })
  await flushPromises()
  return pagina
}

describe('who reads what', () => {
  it('leaves tappe and imprese out of the page of a CSQ', async () => {
    const ridotta = await sentiero(true)
    expect(ridotta.text()).toContain('Mete')
    expect(ridotta.text()).not.toContain('Tappe')
    expect(ridotta.text()).not.toContain('Imprese')
    ridotta.unmount()
    const intera = await sentiero(false)
    expect(intera.text()).toContain('Tappe')
    // The passage stays, without a word about a summary not for the reader.
    expect(intera.text()).toContain('Passaggio da Branco')
    expect(intera.text()).not.toContain('Sintesi per i nuovi capi')
  })

  it('says who reads the summary next to where it is written', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url: string) =>
        String(url).endsWith('/passaggi')
          ? risposta(200, {
              unita: 'Branco',
              puo_preparare: true,
              ragazzi: [{ id: 7, nome: 'Giulia Esploratrice' }],
              destinazioni: [{ id: 2, nome: 'Reparto' }],
              in_uscita: [],
              in_entrata: [],
            })
          : risposta(404, { detail: 'Non trovato' }),
      ),
    )
    const pagina = mount(PassaggiView, { props: { id: 1 }, global: { stubs, plugins: [pinia] } })
    await flushPromises()
    const nuovo = pagina.findAll('button').find((b) => /Prepara un passaggio/.test(b.text()))
    if (nuovo && !pagina.find('#pa-sintesi-chi').exists()) await nuovo.trigger('click')
    expect(pagina.find('#pa-sintesi-chi').text()).toContain('La sintesi la leggono solo i capi')
  })

  it('shows no empty reason of a member not invited', async () => {
    const partecipante = { persona_id: 7, cognome: 'Rossi', nome: 'Ugo', presenza: null }
    for (const motivo of ['Una cosa delicata', null]) {
      vi.stubGlobal(
        'fetch',
        vi.fn(async (url: string) =>
          String(url).endsWith('/eventi/5')
            ? risposta(200, {
                id: 5,
                titolo: 'Uscita',
                tipo: 'USCITA',
                tipo_nome: 'Uscita',
                livello: 'SQUADRIGLIA',
                livello_nome: 'Squadriglia',
                branca: '',
                unita: [1],
                unita_nomi: ['Reparto'],
                squadriglia_id: 1,
                squadriglia: 'Aquile',
                inizio: '2026-03-14T09:00:00+01:00',
                fine: '2026-03-15T17:00:00+01:00',
                luogo: '',
                descrizione: '',
                note_genitori: null,
                cerchia: 'TUTTI',
                cerchia_nome: 'Tutti',
                riunione: false,
                annullato: false,
                motivo_annullamento: '',
                mie: [],
                puo_gestire: false,
                quota: null,
                partecipanti: [{ ...partecipante, stato: 'NON_INVITATO', motivo }],
                puo_presenze: false,
                puo_non_invitare: false,
              })
            : risposta(404, { detail: 'Non trovato' }),
        ),
      )
      const pagina = mount(EventoView, { props: { id: 5 }, global: { stubs, plugins: [pinia] } })
      await flushPromises()
      expect(pagina.text()).toContain('Rossi')
      expect(pagina.text().includes('Una cosa delicata')).toBe(motivo !== null)
      expect(pagina.text()).not.toContain('null')
      pagina.unmount()
    }
  })
})
