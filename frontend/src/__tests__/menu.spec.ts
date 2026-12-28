import { afterEach, describe, expect, it, vi } from 'vitest'

import type { Profilo } from '@/api/qdc'
import { gruppiMenu, nomeProgressione, titoloPagina, vociProfilo } from '@/navigazione/menu'

const BASE: Profilo = {
  email: 'x@example.invalid',
  persona: null,
  branca: 'generico',
  capo: false,
  capogruppo: false,
  tesoriere: false,
  amministratore_tecnico: false,
  squadriglie_guidate: [],
  squadriglie: [],
  mie_iscrizioni: 0,
  iscrizioni_da_decidere: 0,
  capo_in_attesa: false,
  tutelati: [],
  gestisce_quote: false,
  unita_quote: [],
  vede_cassa: false,
  squadriglie_delegate: [],
  eventi_buonacaccia: false,
  formazione_capi: false,
  puo_impersonare: false,
  impersonazione: null,
  imprese_reparto: null,
  unita_servizio: [],
  ambiente: null,
}

const io = { id: 1, nome: 'Mario', cognome: 'Rossi' }
const titoli = (p: Profilo) => gruppiMenu(p).map((g) => g.titolo)
const voci = (p: Profilo, chiave: string) =>
  gruppiMenu(p)
    .find((g) => g.chiave === chiave)
    ?.voci.map((v) => v.nome) ?? []

describe('menu', () => {
  it('a parent sees the family, the notices, the events; the profile has the invitation', () => {
    const genitore = {
      ...BASE,
      persona: io,
      tutelati: [{ id: 2, nome: 'Giulia', cognome: 'Rossi' }],
    }
    expect(titoli(genitore)).toEqual(['Bacheca', 'La mia famiglia', 'Attività'])
    expect(voci(genitore, 'famiglia')).toEqual(['Giulia Rossi'])
    expect(vociProfilo(genitore).map((v) => v.nome)).toEqual([
      'Il mio profilo',
      'A chi rivolgersi',
      'Privacy e preferenze',
      'Password e sicurezza',
      'Le mie quote',
      'Invita nel gruppo',
      'Informazioni',
    ])
  })

  it('someone with nothing to do has no group, and the invitation in the profile', () => {
    expect(titoli(BASE)).toEqual([])
    expect(vociProfilo(BASE).map((v) => v.nome)).toContain('Invita nel gruppo')
  })

  it('a ragazzo of a reparto finds the patrol animals in Amministrazione', () => {
    const ragazzo = { ...BASE, persona: io, vede_animali: true }
    expect(voci(ragazzo, 'amministrazione')).toEqual(['Animali di squadriglia'])
    expect(voci(ragazzo, 'attivita')).not.toContain('Animali di squadriglia')
  })

  it('Il mio gruppo in its order; the rest moved to Amministrazione', () => {
    const capogruppo = {
      ...BASE,
      persona: io,
      branca: 'capi' as const,
      capo: true,
      capogruppo: true,
      vede_lista_attesa: true,
      formazione_capi: true,
      vede_animali: true,
    }
    expect(voci(capogruppo, 'gruppo')).toEqual([
      'Organigramma',
      'Unità',
      'Turni del gruppo',
      'Genitori',
      'Soci',
      'Privacy dei soci',
      'Documenti da verificare',
      'Richieste di iscrizione',
      "Lista d'attesa",
      'Formazione capi',
    ])
    expect(voci(capogruppo, 'attivita')).not.toContain('Formazione capi')
    expect(voci(capogruppo, 'amministrazione')).toEqual(
      expect.arrayContaining(['Modulistica', 'Richieste privacy', 'Animali di squadriglia']),
    )
  })

  it('names the Progressione personale after the branch and the setting', () => {
    const ragazzo = { ...BASE, persona: io }
    expect(nomeProgressione({ ...ragazzo, branca: 'eg' })).toBe('Il mio Sentiero')
    expect(nomeProgressione({ ...ragazzo, branca: 'rs' })).toBe('La mia Strada')
    expect(nomeProgressione({ ...ragazzo, branca: 'lc', ambiente: 'GIUNGLA' })).toBe('La mia Pista')
    expect(nomeProgressione({ ...ragazzo, branca: 'lc', ambiente: 'BOSCO' })).toBe(
      'Il mio Sentiero',
    )
    expect(nomeProgressione({ ...ragazzo, branca: 'lc' })).toBe('La mia Pista')
    expect(nomeProgressione({ ...ragazzo, branca: 'capi', capo: true })).toBe(
      'Progressione personale',
    )
  })

  it('the ragazzi never read «Progressione personale», the capi and the parents do', () => {
    const ragazzo = { ...BASE, persona: io }
    const titolo = (p: Partial<Profilo>) => titoloPagina('sentiero', { ...ragazzo, ...p })
    expect(titolo({ branca: 'eg' })).toBe('Sentiero')
    expect(titolo({ branca: 'rs' })).toBe('Strada')
    expect(titolo({ branca: 'lc', ambiente: 'GIUNGLA' })).toBe('Pista')
    expect(titolo({ branca: 'lc', ambiente: 'BOSCO' })).toBe('Sentiero')
    expect(titolo({ branca: 'capi', capo: true })).toBe('Progressione personale')
    expect(titolo({ branca: 'generico' })).toBe('Progressione personale')
    expect(titoloPagina('eventi', ragazzo)).toBe('Eventi')
    const tutto = JSON.stringify(gruppiMenu({ ...ragazzo, branca: 'eg', squadriglie_guidate: [4] }))
    expect(tutto.toLowerCase()).not.toContain('progressione personale')
  })

  it('the CSQ finds the Sentiero of their patrol, the others do not', () => {
    const csq = { ...BASE, persona: io, branca: 'eg' as const, squadriglie_guidate: [4] }
    expect(voci(csq, 'progressione')).toEqual([
      'Il mio Sentiero',
      'Il Sentiero della mia squadriglia',
    ])
    expect(voci({ ...csq, squadriglie_guidate: [] }, 'progressione')).toEqual(['Il mio Sentiero'])
  })

  it("describes the child's Progressione with the branch's words", () => {
    const descrizione = (p: Profilo) =>
      gruppiMenu(p).find((g) => g.chiave === 'progressione')?.voci[0]?.descrizione
    const ragazzo = { ...BASE, persona: io }
    expect(descrizione({ ...ragazzo, branca: 'eg' })).toBe('Tappe, mete e impegni')
    expect(descrizione({ ...ragazzo, branca: 'rs' })).toBe('Passi, obiettivi e impegni')
    expect(descrizione({ ...ragazzo, branca: 'lc', ambiente: 'BOSCO' })).toBe(
      'Momenti, voli e specialità',
    )
    expect(descrizione({ ...ragazzo, branca: 'lc', ambiente: 'GIUNGLA' })).toBe(
      'Momenti, prede e specialità',
    )
  })

  it('the events on BuonaCaccia hang from Eventi, in the breadcrumb too', () => {
    const capo = {
      ...BASE,
      persona: io,
      branca: 'capi' as const,
      capo: true,
      eventi_buonacaccia: true,
    }
    const elenco = voci(capo, 'attivita')
    expect(elenco.indexOf('Eventi su BuonaCaccia')).toBe(elenco.indexOf('Eventi') + 1)
  })

  it('who is to be registered on BuonaCaccia comes after its events, for the capi only', () => {
    const nome = 'Da iscrivere su BuonaCaccia'
    const capo = {
      ...BASE,
      persona: io,
      branca: 'capi' as const,
      capo: true,
      eventi_buonacaccia: true,
    }
    expect(voci(capo, 'attivita')).not.toContain(nome)
    const elenco = voci({ ...capo, da_iscrivere_buonacaccia: true }, 'attivita')
    expect(elenco.indexOf(nome)).toBe(elenco.indexOf('Eventi su BuonaCaccia') + 1)
  })

  it('only who may refund sees the expenses to refund, with how many wait', () => {
    const capo = { ...BASE, persona: io, branca: 'capi' as const, capo: true }
    expect(voci(capo, 'economia')).not.toContain('Spese da rimborsare')
    const tesoriere = { ...capo, rimborsa_spese: true, spese_da_rimborsare: 2 }
    expect(voci(tesoriere, 'economia')).toContain('Spese da rimborsare')
    const voce = gruppiMenu(tesoriere)
      .find((g) => g.chiave === 'economia')!
      .voci.find((v) => v.nome === 'Spese da rimborsare')!
    expect(voce.contatore).toBe(2)
    expect(voce.to).toBe('/spese-da-rimborsare')
  })

  it('esploratori and guide reach the patrols history', () => {
    // DEC-407
    const tutti = (p: Profilo) => gruppiMenu(p).flatMap((g) => g.voci.map((v) => v.nome))
    const guida = { ...BASE, persona: io, branca: 'eg' as const, storia_squadriglie: true }
    expect(tutti(guida)).toContain('Storia delle squadriglie')
    expect(tutti({ ...guida, storia_squadriglie: false })).not.toContain('Storia delle squadriglie')
  })

  it('who has a totem and the capi reach the tribe; the capi count the images', () => {
    const voce = (p: Profilo) =>
      gruppiMenu(p)
        .flatMap((g) => g.voci)
        .find((v) => v.nome === 'La mia tribù')
    expect(voce({ ...BASE, persona: io, branca: 'eg' as const })).toBeUndefined()
    expect(voce({ ...BASE, persona: io, branca: 'eg' as const, tribu: true })?.to).toBe('/tribu')
    const capo = { ...BASE, persona: io, capo: true, tribu: true, immagini_totem_da_approvare: 3 }
    expect(voce(capo)?.contatore).toBe(3)
  })

  // DEC-460
  it('the Verbali page shows to who reads some minutes', () => {
    const voce = (p: Profilo) =>
      gruppiMenu(p)
        .flatMap((g) => g.voci)
        .find((v) => v.nome === 'Verbali')
    expect(voce({ ...BASE, persona: io })).toBeUndefined()
    expect(voce({ ...BASE, persona: io, verbali: true })?.to).toBe('/verbali')
    // Not between the Riunioni and their Calendario, which would look like its own entry.
    const attivita = gruppiMenu({ ...BASE, persona: io, verbali: true }).find(
      (g) => g.chiave === 'attivita',
    )!
    const nomi = attivita.voci.map((v) => v.nome)
    expect(nomi.indexOf('Calendario')).toBe(nomi.indexOf('Riunioni') + 1)
  })

  // DEC-421, DEC-422
  it('Babbo Natale segreto shows only when the profile allows it', () => {
    const voce = (p: Profilo) =>
      gruppiMenu(p)
        .flatMap((g) => g.voci)
        .find((v) => v.nome === 'Babbo Natale segreto')
    expect(voce({ ...BASE, persona: io, branca: 'eg' as const })).toBeUndefined()
    const partecipa = { ...BASE, persona: io, branca: 'eg' as const, babbo_natale: true }
    expect(voce(partecipa)?.to).toBe('/babbo-natale')
  })

  it('a capo reaches the other units from one entry, after their own', () => {
    const capo = {
      ...BASE,
      persona: io,
      branca: 'capi' as const,
      capo: true,
      unita_servizio: [{ id: 7, nome: 'Reparto Antares (N1)', tipo: 'REPARTO', branca: 'EG' }],
      altre_unita: [{ id: 8, nome: 'Clan/Fuoco Hirpinia (T1)', tipo: 'CLAN_FUOCO', branca: 'RS' }],
    }
    expect(voci(capo, 'progressione')).toEqual([
      'Reparto Antares (N1)',
      'Imprese',
      'Passaggi',
      'Altre unità',
    ])
    expect(voci({ ...capo, altre_unita: [] }, 'progressione')).not.toContain('Altre unità')
  })

  it('the badges to hand over come first, with their number', () => {
    const capo = {
      ...BASE,
      persona: io,
      branca: 'capi' as const,
      capo: true,
      unita_servizio: [{ id: 7, nome: 'Reparto Antares (N1)', tipo: 'REPARTO', branca: 'EG' }],
      distintivi_da_consegnare: 3,
    }
    const prima = gruppiMenu(capo).find((g) => g.chiave === 'progressione')!.voci[0]!
    expect([prima.nome, prima.to, prima.contatore]).toEqual([
      'Distintivi da consegnare',
      '/distintivi',
      3,
    ])
    const clan = [{ id: 8, nome: 'Clan', tipo: 'CLAN_FUOCO', branca: 'RS' }]
    const solo = { ...capo, unita_servizio: clan, distintivi_da_consegnare: 0 }
    expect(voci(solo, 'progressione')).not.toContain('Distintivi da consegnare')
  })

  it('a capo sees the units they serve under Progressione personale', () => {
    const capo = {
      ...BASE,
      persona: io,
      branca: 'capi' as const,
      capo: true,
      unita_servizio: [
        { id: 7, nome: 'Reparto Antares (N1)', tipo: 'REPARTO', branca: 'EG' },
        { id: 8, nome: 'Clan/Fuoco Hirpinia (T1)', tipo: 'CLAN_FUOCO', branca: 'RS' },
      ],
    }
    expect(voci(capo, 'progressione')).toEqual([
      'Reparto Antares (N1)',
      'Imprese',
      'Passaggi',
      'Clan/Fuoco Hirpinia (T1)',
      'Carta di clan',
      'Passaggi',
    ])
    // Each unit is one block: with two parallel reparti, whose Passaggi are which is clear.
    const progressione = gruppiMenu(capo).find((g) => g.chiave === 'progressione')!.voci
    expect(progressione.map((v) => v.sezione)).toEqual([
      'Reparto Antares (N1)',
      'Reparto Antares (N1)',
      'Reparto Antares (N1)',
      'Clan/Fuoco Hirpinia (T1)',
      'Clan/Fuoco Hirpinia (T1)',
      'Clan/Fuoco Hirpinia (T1)',
    ])
    expect(progressione[0]!.nomeInSezione).toBe('Progressione')
    // The block's title leads to the unit's page, which the capi open (DEC-404).
    expect(progressione[0]!.sezioneTo).toEqual({ name: 'unita-dettaglio', params: { id: 7 } })
    const inAttesa = gruppiMenu({ ...capo, capo: false }).find((g) => g.chiave === 'progressione')
    expect(inAttesa?.voci[0]?.sezioneTo).toBeUndefined()
    expect(voci(capo, 'gruppo')).toEqual([
      'Organigramma',
      'Unità',
      'Turni del gruppo',
      'Genitori',
      'Soci',
      'Privacy dei soci',
      'Documenti da verificare',
      'Richieste di iscrizione',
    ])
    expect(titoli(capo)).not.toContain('BuonaStrada')
  })

  it('the capigruppo get BuonaStrada with the counters', () => {
    const capogruppo = {
      ...BASE,
      persona: io,
      capo: true,
      capogruppo: true,
      iscrizioni_da_inserire: 2,
    }
    const gruppo = gruppiMenu(capogruppo, { correzioni: 3 }).find((g) => g.chiave === 'buonastrada')
    expect(gruppo?.voci.map((v) => [v.nome, v.contatore])).toEqual([
      ['Importa da BuonaStrada', undefined],
      ['Iscrizioni da inserire', 2],
      ['Correzioni da inoltrare', 3],
    ])
  })

  describe('pannello di amministrazione', () => {
    const tecnico = { ...BASE, amministratore_tecnico: true }
    const installata = (si: boolean) =>
      vi.stubGlobal('matchMedia', (q: string) => ({ matches: si && q.includes('standalone') }))
    afterEach(() => vi.unstubAllGlobals())

    it('compare nella scheda del browser', () => {
      installata(false)
      expect(voci(tecnico, 'amministrazione')).toContain('Pannello di amministrazione')
      // DEC-446
      expect(voci(tecnico, 'amministrazione')).toContain('Aggiornamenti')
      expect(voci({ ...BASE, capogruppo: true }, 'amministrazione')).not.toContain('Aggiornamenti')
    })

    it("non compare nell'app installata", () => {
      installata(true)
      const elenco = voci(tecnico, 'amministrazione')
      expect(elenco).not.toContain('Pannello di amministrazione')
      expect(elenco).not.toContain('Aggiornamenti')
      expect(elenco).toContain('Account')
    })
  })
})
