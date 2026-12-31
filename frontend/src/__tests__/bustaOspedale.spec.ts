import { flushPromises, mount, RouterLinkStub } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { ErroreApi } from '@/api/http'
import { api, type BustaOspedale as Busta, type Sanitarie } from '@/api/qdc'
import BustaOspedale from '@/components/BustaOspedale.vue'
import * as buste from '@/offline/buste'
import { cancellaTutto, db, svuotaDatiLocali, type DatabaseQdc } from '@/offline/db'
import * as cassaforte from '@/sicurezza/cassaforte'
import { impostaImpersonazione } from '@/sicurezza/impersonazione'
import BustaOspedaleView from '@/views/BustaOspedaleView.vue'

import { cassaforteSbloccata, nuovoDatabase } from './aiuti'

// The envelope for the hospital on the device (DEC-595).
const SANITARIE = {
  compilate: true,
  nessuna_allergia: true,
  nessun_farmaco: true,
  esigenze_alimentari: '',
  allergie: [],
  farmaci: [],
  tessera_sanitaria: '80380000000000000000',
  genitori: [],
  inserite_da: null,
  aggiornate_il: null,
  puo_modificare: false,
} as unknown as Sanitarie

const DOMANI = () => new Date(Date.now() + 86_400_000).toISOString()

const busta = (altro: Partial<Busta> = {}): Busta => ({
  evento_id: 7,
  titolo: 'Uscita di primavera',
  scaricata_il: new Date().toISOString(),
  scade_il: DOMANI(),
  persone: [
    {
      id: 1,
      nome: 'Giulia',
      cognome: 'Esploratrice',
      data_nascita: '2014-05-05',
      luogo_nascita: 'Avellino',
      codice_fiscale: '',
      cellulare: '',
      capo: false,
      sanitarie: SANITARIE,
      reperibilita_evento: { nome: 'Zia Pina', telefono: '333111' },
    },
  ],
  scansioni: [
    {
      persona_id: 1,
      tipo: 'TESSERA',
      tipo_nome: 'Tessera sanitaria',
      id: 11,
      tipo_contenuto: 'image/png',
      motivo: '',
    },
    {
      persona_id: 1,
      tipo: 'DOCUMENTO',
      tipo_nome: "Documento d'identità",
      id: null,
      tipo_contenuto: '',
      motivo: "Mai caricato nell'app.",
    },
  ],
  ...altro,
})

let database: DatabaseQdc

beforeEach(async () => {
  database = await nuovoDatabase()
  await cassaforteSbloccata()
  vi.spyOn(api, 'busta').mockImplementation(async () => busta())
  vi.spyOn(api, 'scansioneBusta').mockImplementation(async () => new Blob(['TESSERA-DI-GIULIA']))
})

afterEach(async () => {
  impostaImpersonazione(false)
  vi.restoreAllMocks()
  await database.delete()
})

describe('busta per l’ospedale sul dispositivo', () => {
  it('tiene schede e scansioni cifrate, senza nomi in chiaro, e le rilegge senza rete', async () => {
    await buste.scaricaBusta(7, undefined, database)
    const righe = [...(await database.buste.toArray()), ...(await database.scansioni.toArray())]
    expect(righe).toHaveLength(2)
    // The encrypted bytes too, read as text.
    const inChiaro = righe
      .flatMap((r) => [JSON.stringify(r), ...Object.values(r.valore)])
      .map((v) => (typeof v === 'string' ? v : new TextDecoder().decode(v as Uint8Array)))
      .join(' ')
    for (const segreto of ['Giulia', 'Esploratrice', 'primavera', '80380', 'TESSERA-DI'])
      expect(inChiaro).not.toContain(segreto)

    const letta = await buste.leggiBusta(7, database)
    expect(letta?.persone[0]?.sanitarie.tessera_sanitaria).toBe('80380000000000000000')
    expect(letta?.scansioni.map((s) => s.motivo)).toEqual(['', "Mai caricato nell'app."])
    const scansione = await buste.leggiScansione(7, 11, database)
    expect(atob(scansione!.split(',')[1]!)).toBe('TESSERA-DI-GIULIA')
    expect(await buste.busteSulDispositivo(database)).toMatchObject([
      { evento: 7, titolo: 'Uscita di primavera' },
    ])
    // Locked: nothing is read.
    cassaforte.blocca()
    expect(await buste.leggiBusta(7, database)).toBeNull()
    expect(await buste.leggiScansione(7, 11, database)).toBeNull()
  })

  it('una scansione che non arriva non ferma le altre e la busta dice perché', async () => {
    vi.mocked(api.scansioneBusta).mockRejectedValue(
      new ErroreApi(424, { detail: 'Non si trova sul Drive del gruppo.' }),
    )
    const avanti = vi.fn()
    await buste.scaricaBusta(7, avanti, database)
    expect(avanti).toHaveBeenLastCalledWith(1, 1)
    const letta = await buste.leggiBusta(7, database)
    expect(letta?.persone).toHaveLength(1)
    expect(letta?.scansioni[0]?.motivo).toBe('Non si trova sul Drive del gruppo.')

    vi.mocked(api.scansioneBusta).mockRejectedValue(new TypeError('Failed to fetch'))
    await buste.scaricaBusta(7, undefined, database)
    expect((await buste.leggiBusta(7, database))?.scansioni[0]?.motivo).toBe(buste.NON_SCARICATA)
  })

  it('scaricandola di nuovo tiene la scansione già presa e toglie quelle sostituite', async () => {
    await buste.scaricaBusta(7, undefined, database)
    vi.mocked(api.scansioneBusta).mockRejectedValue(new TypeError('Failed to fetch'))
    await buste.scaricaBusta(7, undefined, database)
    expect((await buste.leggiBusta(7, database))?.scansioni[0]?.motivo).toBe('')
    expect(await buste.leggiScansione(7, 11, database)).not.toBeNull()
    // A newer document took its place.
    const nuova = busta()
    nuova.scansioni[0]!.id = 12
    vi.mocked(api.busta).mockResolvedValue(nuova)
    await buste.scaricaBusta(7, undefined, database)
    expect(await buste.leggiScansione(7, 11, database)).toBeNull()
  })

  it('si cancella da sola passato il giorno, anche con l’app bloccata', async () => {
    await buste.scaricaBusta(7, undefined, database)
    cassaforte.blocca()
    await buste.eliminaScadute(database)
    expect(await database.buste.count()).toBe(1)
    await buste.eliminaScadute(database, new Date(Date.now() + 2 * 86_400_000))
    expect(await database.buste.count()).toBe(0)
    expect(await database.scansioni.count()).toBe(0)
  })

  it('se ne va quando il server dice che non vale più, mai per un errore', async () => {
    await buste.scaricaBusta(7, undefined, database)
    const stato = vi.spyOn(api, 'statoBusta')
    for (const errore of [new TypeError('Failed to fetch'), new ErroreApi(403, {})]) {
      stato.mockRejectedValueOnce(errore)
      await buste.controllaBuste(database)
      expect(await database.buste.count()).toBe(1)
    }
    // The end was moved.
    const dopo = new Date(Date.now() + 3 * 86_400_000).toISOString()
    stato.mockResolvedValueOnce({ valida: true, scade_il: dopo })
    await buste.controllaBuste(database)
    expect((await buste.leggiBusta(7, database))?.scade_il).toBe(dopo)
    stato.mockResolvedValueOnce({ valida: false, scade_il: null })
    await buste.controllaBuste(database)
    expect(await database.buste.count()).toBe(0)
    expect(await database.scansioni.count()).toBe(0)
  })

  it('eliminata mentre si scarica, non torna', async () => {
    vi.mocked(api.scansioneBusta).mockImplementation(async () => {
      await buste.eliminaBusta(7, database)
      return new Blob(['x'])
    })
    await expect(buste.scaricaBusta(7, undefined, database)).rejects.toThrow()
    expect(await database.buste.count()).toBe(0)
    expect(await database.scansioni.count()).toBe(0)
  })

  it('mai al posto di un’altra persona, e con l’uscita o la revoca sparisce', async () => {
    impostaImpersonazione(true)
    await expect(buste.scaricaBusta(7, undefined, database)).rejects.toThrow()
    expect(api.busta).not.toHaveBeenCalled()
    impostaImpersonazione(false)
    for (const svuota of [svuotaDatiLocali, cancellaTutto]) {
      await cassaforteSbloccata()
      await buste.scaricaBusta(7, undefined, database)
      await svuota(database)
      await cassaforte.rileggi()
      expect(await database.buste.count()).toBe(0)
      expect(await database.scansioni.count()).toBe(0)
    }
  })
})

describe('le pagine della busta', () => {
  const global = { stubs: { RouterLink: RouterLinkStub } }
  const giorno = (n: number) => new Date(Date.now() + n * 86_400_000).toLocaleDateString('sv-SE')

  beforeEach(async () => {
    setActivePinia(createPinia())
    // The pages use the app's own database.
    cassaforte.usaDatabase(db)
    await cancellaTutto()
    await cassaforte.inizializza()
    await cassaforteSbloccata()
  })
  afterEach(() => cancellaTutto())

  it('prima dei tre giorni dice da quando si scarica', async () => {
    const dati = { dal: giorno(2), al: giorno(6), aperta: false }
    const pagina = mount(BustaOspedale, { props: { evento: 7, busta: dati }, global })
    await flushPromises()
    expect(pagina.text()).toContain('Si scarica dal')
    expect(pagina.find('button').exists()).toBe(false)
  })

  it('si scarica, dice che cosa manca e si apre dalla copia', async () => {
    const dati = { dal: giorno(-1), al: giorno(1), aperta: true }
    const pagina = mount(BustaOspedale, { props: { evento: 7, busta: dati }, global })
    await flushPromises()
    await pagina.find('button').trigger('click')
    await vi.waitFor(() => expect(pagina.text()).toContain('Manca un documento'))
    await vi.waitFor(() => expect(pagina.text()).toContain('Elimina da questo dispositivo'))

    vi.mocked(api.busta).mockRejectedValue(new TypeError('Failed to fetch'))
    const letta = mount(BustaOspedaleView, { props: { id: 7 }, global })
    await vi.waitFor(() => expect(letta.text()).toContain('Esploratrice Giulia'))
    expect(letta.text()).toContain('80380000000000000000')
    expect(letta.text()).toContain('Zia Pina')
    expect(letta.text()).toContain("Mai caricato nell'app.")
    await letta.find('details button').trigger('click')
    await vi.waitFor(() => expect(letta.find('img').attributes('src')).toContain('base64,'))
  })
})
