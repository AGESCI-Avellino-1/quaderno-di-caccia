/**
 * Who is using the app, and what they may see (from /api/v1/io).
 *
 * The profile is cached (encrypted) on the device so the app opens at camp without
 * network. Visibility rules live ONLY in the backend (apps/permessi/policy.py): the
 * flags here just hide menu items, they never protect data.
 */
import { defineStore } from 'pinia'
import { computed, ref, watch } from 'vue'

import { allauth } from '@/api/allauth'
import { api, type Profilo } from '@/api/qdc'
import { controllaBuste } from '@/offline/buste'
import { leggiConCache, leggiDallaCache, salvabile, svuotaCache } from '@/offline/cache'
import type { ConfigurazioneProtezione } from '@/offline/db'
import * as cassaforte from '@/sicurezza/cassaforte'
import { ricollegaDispositivo } from '@/sicurezza/dispositivo'
import { impostaImpersonazione } from '@/sicurezza/impersonazione'
import { chiudiSessione } from '@/sicurezza/sessioneDaChiudere'
import { useSitoStore } from '@/stores/sito'

/** The fingerprint of the permissions the copies on this device were made with. */
async function improntaSalvata(): Promise<string | undefined> {
  try {
    return (await leggiDallaCache<Profilo>('profilo'))?.dati.impronta_permessi
  } catch {
    return undefined
  }
}

/** The server has this browser with a PIN and it has none, or the other way round: a login that
 * came back from Google or Apple, a choice made without the network. */
async function allineaDispositivo(dati: Profilo): Promise<void> {
  if (dati.impersonazione || dati.dispositivo_protetto === undefined) return
  if (cassaforte.stato.value === 'da_configurare') return
  if (dati.dispositivo_protetto === cassaforte.protetta()) return
  await ricollegaDispositivo().catch(() => undefined)
}

export const useSessioneStore = defineStore('sessione', () => {
  const profilo = ref<Profilo | null>(null)
  const pronta = ref(false)
  /** Set when the profile comes from the device copy (offline start). */
  const profiloDel = ref<string | null>(null)

  const autenticato = computed(() => profilo.value !== null)
  const capo = computed(() => profilo.value?.capo ?? false)
  const capogruppo = computed(() => profilo.value?.capogruppo ?? false)
  const puoImportare = computed(
    () =>
      !!profilo.value &&
      (profilo.value.capogruppo ||
        profilo.value.amministratore_tecnico ||
        !!profilo.value.delegato_censimenti),
  )

  async function carica() {
    try {
      // Who left this device is out, even if the server has not been told yet.
      if (!(await chiudiSessione())) {
        profilo.value = null
        return
      }
      let sessione = null
      try {
        sessione = await allauth.sessione()
      } catch {
        sessione = null // offline: fall back to the cached profile below
      }
      if (sessione && !sessione.meta?.is_authenticated) {
        profilo.value = null
        return
      }
      // The flag is set before the copy would be saved: while acting as another user
      // the profile (and everything else) stays off the device.
      const prima = await improntaSalvata()
      const letto = await leggiConCache('profilo', async () => {
        const dati = await api.profilo()
        impostaImpersonazione(!!dati.impersonazione)
        // The roles, the units served or the children changed: the copies made with the old
        // ones go before anything shows (DEC-594). Also those of an app older than this.
        if (salvabile() && prima !== dati.impronta_permessi) await svuotaCache()
        return dati
      })
      // Another account on this device: the previous one's data must go (DEC-97). Not
      // when a capo is acting as someone else: the device and its data stay the capo's.
      // Asked to the device: another tab may have changed it since this one was opened.
      const { email } = letto.dati
      const diUnAltro = (c?: ConfigurazioneProtezione) => !!c && c.proprietario !== email
      if (!letto.dati.impersonazione && diUnAltro(await cassaforte.rileggi())) {
        await cassaforte.cancella('altro_account', diUnAltro)
      }
      profilo.value = letto.dati
      profiloDel.value = letto.copiaDel
      if (letto.copiaDel === null) await allineaDispositivo(letto.dati)
      // The envelopes for the hospital whose event or role is over (DEC-595).
      if (letto.copiaDel === null) void controllaBuste().catch(() => {})
      // The server says its version only to who is logged in: asked again after the login.
      const sito = useSitoStore()
      if (letto.copiaDel === null && !sito.versioneServer) void sito.carica()
    } catch {
      profilo.value = null
    } finally {
      pronta.value = true
    }
  }

  function dimentica() {
    profilo.value = null
    profiloDel.value = null
    pronta.value = false
  }

  /** Start acting as another user: a full reload, so no view keeps the capo's data. */
  async function impersona(dati: { utente_id?: number; persona_id?: number; motivo: string }) {
    await api.iniziaImpersonazione(dati)
    window.location.assign('/')
  }

  /** Look at the app as someone else, view only (DEC-528): a full reload, like above. */
  async function guardaCome(dati: { persona_id: number; ruolo: string }) {
    await api.iniziaVisione(dati)
    window.location.assign('/')
  }

  async function tornaATe() {
    try {
      await api.fineImpersonazione()
    } finally {
      impostaImpersonazione(false)
      window.location.assign('/')
    }
  }

  /** The session on the server ends with the data here, or as soon as the network is back. */
  async function esci() {
    dimentica()
    await cassaforte.cancella('uscita')
  }

  // Branch colours (DEC-72): <html data-branca="eg"> switches the CSS variables.
  watch(
    () => profilo.value?.branca ?? 'generico',
    (branca) => {
      document.documentElement.dataset.branca = branca
    },
    { immediate: true },
  )

  return {
    profilo,
    pronta,
    profiloDel,
    autenticato,
    capo,
    capogruppo,
    puoImportare,
    carica,
    dimentica,
    esci,
    impersona,
    guardaCome,
    tornaATe,
  }
})
