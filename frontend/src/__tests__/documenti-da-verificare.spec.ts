import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { api, type DocumentoDaVerificare, type PrivacyPersona } from '@/api/qdc'
import { useSessioneStore } from '@/stores/sessione'
import DocumentiDaVerificareView from '@/views/DocumentiDaVerificareView.vue'

const route = { query: {} as Record<string, string> }
vi.mock('vue-router', async (originale) => ({
  ...(await originale<typeof import('vue-router')>()),
  useRoute: () => route,
}))

beforeEach(() => {
  setActivePinia(createPinia())
  route.query = {}
  vi.spyOn(useSessioneStore(), 'carica').mockResolvedValue(undefined)
})
afterEach(() => vi.restoreAllMocks())

const documento = (dati: Partial<DocumentoDaVerificare>): DocumentoDaVerificare => ({
  genere: 'PRIVACY',
  id: 1,
  persona_id: 1,
  nome: 'Giulia',
  cognome: 'Rossi',
  unita: 'Reparto Antares (N1)',
  documento: 'Privacy firmata (soci minorenni)',
  tipo: 'MINORI',
  nome_file: 'privacy-1.pdf',
  tipo_contenuto: 'application/pdf',
  caricato_il: '2026-11-01T10:00:00Z',
  ...dati,
})

const DOCUMENTI = [
  documento({}),
  documento({
    genere: 'SANITARIO',
    id: 5,
    persona_id: 2,
    nome: 'Luca',
    cognome: 'Bianchi',
    unita: 'Branco Seeonee (L1)',
    documento: 'Scheda sanitaria firmata',
    tipo: 'SCHEDA',
    nome_file: 'scheda.pdf',
  }),
]

function monta() {
  return mount(DocumentiDaVerificareView, {
    global: { stubs: { RouterLink: true, LettorePdf: true } },
  })
}

// DEC-516: the documents checked one after the other.
describe('Documenti da verificare', () => {
  it('checks a privacy form, then the next one comes; «Salta» puts it at the end', async () => {
    vi.spyOn(api, 'documentiDaVerificare').mockResolvedValue({ documenti: DOCUMENTI, drive: true })
    const verifica = vi.spyOn(api, 'verificaPrivacy').mockResolvedValue({} as PrivacyPersona)
    const pagina = monta()
    await flushPromises()
    expect(pagina.get('[data-conteggio]').text()).toContain('Ancora da verificare: 2')
    expect(pagina.get('[data-documento]').attributes('data-documento')).toBe('PRIVACY:1')
    await pagina.get('[data-salta]').trigger('click')
    expect(pagina.get('[data-documento]').attributes('data-documento')).toBe('SANITARIO:5')
    await pagina.get('[data-salta]').trigger('click')
    await pagina.get('#foto-si').setValue(true)
    await pagina.get('#comm-no').setValue(true)
    await pagina.get('[data-verifica]').trigger('submit')
    await flushPromises()
    expect(verifica).toHaveBeenCalledWith(1, {
      valida: true,
      consenso_foto: true,
      consenso_commerciale: false,
    })
    expect(pagina.text()).toContain('Segnato valido')
    expect(pagina.get('[data-documento]').attributes('data-documento')).toBe('SANITARIO:5')
    expect(pagina.get('[data-conteggio]').text()).toContain('fatti ora: 1')
  })

  it('a signed medical form asks the day of the signature before it is saved', async () => {
    vi.spyOn(api, 'documentiDaVerificare').mockResolvedValue({ documenti: DOCUMENTI, drive: true })
    const drive = vi.spyOn(api, 'allegatoSulDrive').mockResolvedValue({
      allegati: [],
      tipi: [],
      puo_caricare: false,
      puo_verificare: true,
      drive: true,
    })
    // From the census table: that member's documents first.
    route.query = { persona: '2' }
    const pagina = monta()
    await flushPromises()
    expect(pagina.get('[data-documento]').attributes('data-documento')).toBe('SANITARIO:5')
    expect(pagina.get('[data-drive]').attributes('disabled')).toBeDefined()
    await pagina.get('#documento-firmata-il').setValue('2026-10-20')
    await pagina.get('[data-drive]').trigger('click')
    await flushPromises()
    expect(drive).toHaveBeenCalledWith(5, '2026-10-20')
    expect(pagina.get('[data-documento]').attributes('data-documento')).toBe('PRIVACY:1')
  })

  it('a medical document not good is refused with a reason for the family', async () => {
    vi.spyOn(api, 'documentiDaVerificare').mockResolvedValue({
      documenti: [DOCUMENTI[1]!],
      drive: false,
    })
    const rifiuta = vi.spyOn(api, 'rifiutaAllegatoSanitario').mockResolvedValue({
      allegati: [],
      tipi: [],
      puo_caricare: false,
      puo_verificare: true,
      drive: false,
    })
    const pagina = monta()
    await flushPromises()
    expect(pagina.find('[data-drive]').exists()).toBe(false)
    await pagina.get('#documento-rifiuta').setValue(true)
    expect(pagina.find('[data-computer]').exists()).toBe(false)
    await pagina.get('#documento-motivo').setValue('Foto sfocata')
    await pagina.get('[data-rifiuto]').trigger('submit')
    await flushPromises()
    expect(rifiuta).toHaveBeenCalledWith(5, 'Foto sfocata')
    expect(pagina.text()).toContain('Rifiutato')
    expect(pagina.find('[data-niente]').exists()).toBe(true)
  })

  it('a signed form with no medical form in the app asks to transcribe it first', async () => {
    // DEC-517
    vi.spyOn(api, 'documentiDaVerificare').mockResolvedValue({
      documenti: [{ ...DOCUMENTI[1]!, scheda_compilata: false, puo_trascrivere: true }],
      drive: true,
    })
    const pagina = monta()
    await flushPromises()
    expect(pagina.find('[data-senza-scheda]').text()).toContain('non è ancora nell')
    expect(pagina.find('[data-trascrivi]').exists()).toBe(true)
    expect(pagina.find('[data-drive]').exists()).toBe(false)
    expect(pagina.find('[data-computer]').exists()).toBe(false)
  })

  it('filters by unit and says when nothing is left', async () => {
    vi.spyOn(api, 'documentiDaVerificare').mockResolvedValue({ documenti: [], drive: false })
    const pagina = monta()
    await flushPromises()
    expect(pagina.find('[data-niente]').exists()).toBe(true)
  })
})
