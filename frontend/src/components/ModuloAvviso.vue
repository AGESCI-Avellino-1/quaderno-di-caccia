<script setup lang="ts">
import { computed, defineAsyncComponent, nextTick, reactive, ref } from 'vue'

import {
  api,
  type Avviso,
  type AvvisoIn,
  type DestinatariAvviso,
  type LuogoAvviso,
} from '@/api/qdc'
import AllegatiAvviso from '@/components/AllegatiAvviso.vue'
import SchedaAvviso from '@/components/SchedaAvviso.vue'
import SceltaChip from '@/components/SceltaChip.vue'
import { useErrore } from '@/composables/useErrore'

// Writing a notice (DEC-545): a draft saved when wanted, a preview, then out at once or at a
// chosen hour. A published one is only changed: no new email, no going back to a draft.
const EditorTesto = defineAsyncComponent(() => import('@/components/EditorTesto.vue'))

const props = defineProps<{
  avviso: Avviso | null
  pubblicaIn: LuogoAvviso[]
  coppie: LuogoAvviso[]
}>()
/** `esito`: what to tell; empty when nothing was saved. */
const emit = defineEmits<{ chiuso: [esito: string] }>()
const { errore, inCorso, esegui } = useErrore()

const DESTINATARI: { valore: DestinatariAvviso; nome: string }[] = [
  { valore: 'FAMIGLIE', nome: 'Famiglie e ragazzi/e' },
  { valore: 'TUTTI', nome: 'Tutti, capi compresi' },
  { valore: 'GENITORI', nome: 'Solo i genitori' },
  { valore: 'RAGAZZI', nome: 'Solo i ragazzi/e' },
  { valore: 'CAPI', nome: 'Comunità capi' },
]
const QUANDO = [
  { valore: 'SUBITO' as const, nome: 'Subito' },
  { valore: 'POI' as const, nome: 'A un giorno e ora' },
]

function traGiorni(giorni: number): string {
  const d = new Date()
  d.setDate(d.getDate() + giorni)
  return d.toLocaleDateString('sv')
}
const oggi = traGiorni(0)
/** For a datetime-local field: "2026-12-24T18:30", in the device's time. */
const inLocale = (iso: string) => new Date(iso).toLocaleString('sv').slice(0, 16).replace(' ', 'T')

/** A place in the list: a unit alone, or with the one linked to it (DEC-546). */
const chiave = (unita: number | null, insieme: boolean) => `${unita ?? ''}${insieme ? '+' : ''}`

const primo = props.pubblicaIn[0]
const modulo = reactive({
  titolo: props.avviso?.titolo ?? '',
  testo: props.avviso?.testo ?? '',
  video: props.avviso?.video ?? '',
  dove: props.avviso
    ? chiave(props.avviso.unita_id, props.avviso.con_collegata)
    : chiave(primo?.unita_id ?? null, false),
  destinatari: props.avviso?.destinatari ?? primo?.destinatari[0] ?? 'FAMIGLIE',
  scade_il: props.avviso?.scade_il ?? traGiorni(14),
  invia_email: props.avviso?.invia_email ?? false,
  quando: props.avviso?.pubblica_il ? ('POI' as const) : ('SUBITO' as 'SUBITO' | 'POI'),
  pubblica_il: props.avviso?.pubblica_il ? inLocale(props.avviso.pubblica_il) : '',
})
const allegati = ref(props.avviso?.allegati ?? [])
const id = ref(props.avviso?.id ?? null)
const pubblicato = props.avviso?.stato === 'PUBBLICATO'

const voce = (d: LuogoAvviso, insieme: boolean) => ({
  ...d,
  insieme,
  chiave: chiave(d.unita_id, insieme),
})
// Who the user may address there: any capo writes to the Co.Ca. (DEC-218). The place of a
// notice of someone else's may not be among them: it stays as it is.
const luoghi = computed(() => {
  const a = props.avviso
  // The two linked units together come just before the first of them.
  const tutti = props.pubblicaIn.flatMap((d) => [
    ...props.coppie.filter((c) => c.unita_id === d.unita_id).map((c) => voce(c, true)),
    voce(d, false),
  ])
  if (!a || tutti.some((d) => d.chiave === chiave(a.unita_id, a.con_collegata))) return tutti
  const suo = { unita_id: a.unita_id, nome: a.dove, destinatari: [a.destinatari] }
  return [...tutti, voce(suo, a.con_collegata)]
})
const scelto = computed(() => luoghi.value.find((d) => d.chiave === modulo.dove))
const destinatariPossibili = computed(() =>
  DESTINATARI.filter((d) => scelto.value?.destinatari.includes(d.valore)),
)
function adattaDestinatari() {
  const possibili = destinatariPossibili.value
  if (possibili.length && !possibili.some((d) => d.valore === modulo.destinatari)) {
    modulo.destinatari = possibili[0]!.valore
  }
}

const conFoto = computed(() => modulo.testo.includes('<img'))

function corpo(pubblica_il: string | null): AvvisoIn {
  return {
    titolo: modulo.titolo,
    testo: modulo.testo,
    video: modulo.video,
    unita_id: scelto.value?.unita_id ?? null,
    con_collegata: scelto.value?.insieme ?? false,
    destinatari: modulo.destinatari,
    scade_il: modulo.scade_il,
    invia_email: modulo.invia_email,
    pubblica_il,
  }
}

async function salva(pubblica_il: string | null): Promise<Avviso> {
  const dati = corpo(pubblica_il)
  const salvato = id.value ? await api.modificaAvviso(id.value, dati) : await api.creaAvviso(dati)
  id.value = salvato.id
  return salvato
}

/** An image or an attachment needs a notice to belong to. */
async function assicura(): Promise<number> {
  return id.value ?? (await salva(null)).id
}
const caricaImmagine = async (file: File) => api.caricaImmagineAvviso(await assicura(), file)

async function conferma() {
  if (modulo.quando === 'POI' && !pubblicato && !modulo.pubblica_il) {
    errore.value = "Scegli il giorno e l'ora in cui pubblicarlo."
    return
  }
  const fatto = await esegui(async () => {
    if (pubblicato) {
      await salva(null)
      return 'Avviso modificato.'
    }
    if (modulo.quando === 'POI') {
      const salvato = await salva(new Date(modulo.pubblica_il).toISOString())
      const quando = new Date(salvato.pubblica_il!).toLocaleString('it-IT', {
        dateStyle: 'full',
        timeStyle: 'short',
      })
      return `Avviso pianificato: esce ${quando}.`
    }
    await api.pubblicaAvviso((await salva(null)).id)
    return 'Avviso pubblicato.'
  })
  if (fatto) emit('chiuso', fatto)
}

async function salvaBozza() {
  if (await esegui(() => salva(null))) emit('chiuso', 'Bozza salvata.')
}

function annulla() {
  // A draft born with an image or an attachment stays: say so, or it would be a surprise.
  const nata = !props.avviso && id.value !== null
  emit('chiuso', nata ? "La bozza è rimasta nell'elenco: se non ti serve, toglila." : '')
}

const anteprima = ref<Avviso | null>(null)
const riquadro = ref<HTMLElement | null>(null)
async function mostraAnteprima() {
  const pulito = await esegui(() =>
    api.anteprimaAvviso({ testo: modulo.testo, video: modulo.video }),
  )
  if (!pulito) return
  anteprima.value = {
    ...pulito,
    id: 0,
    titolo: modulo.titolo,
    unita_id: null,
    con_collegata: false,
    dove: scelto.value?.nome ?? '',
    destinatari: modulo.destinatari,
    destinatari_nome: DESTINATARI.find((d) => d.valore === modulo.destinatari)!.nome,
    scade_il: modulo.scade_il,
    stato: 'PUBBLICATO',
    pubblicato_il: props.avviso?.pubblicato_il ?? new Date().toISOString(),
    pubblica_il: null,
    invia_email: modulo.invia_email,
    autore: props.avviso?.autore ?? '',
    email_inviata: false,
    scaduto: false,
    puo_modificare: false,
    allegati: allegati.value,
  }
  await nextTick()
  riquadro.value?.scrollIntoView?.({ behavior: 'smooth', block: 'nearest' })
}
</script>

<template>
  <form class="card card-body mb-5" @submit.prevent="conferma">
    <div class="row g-3">
      <div class="col-12">
        <label class="form-label small" for="avv-titolo">Titolo</label>
        <input
          id="avv-titolo"
          v-model="modulo.titolo"
          class="form-control form-control-sm"
          maxlength="160"
          required
        />
      </div>
      <div class="col-12">
        <EditorTesto v-model="modulo.testo" etichetta="Testo" immagini :carica="caricaImmagine" />
        <div v-if="conFoto" class="alert theme-warning small mt-1 mb-0" role="note" data-foto>
          <div>
            Se nelle foto ci sono persone, soprattutto minori, controlla di poterle pubblicare. Le
            foto nel testo arrivano anche nelle email: da lì non si possono più togliere.
          </div>
        </div>
      </div>
      <div class="col-12">
        <label class="form-label small" for="avv-video">Video su Google Drive (facoltativo)</label>
        <input
          id="avv-video"
          v-model="modulo.video"
          type="url"
          class="form-control form-control-sm"
          placeholder="https://drive.google.com/file/d/…"
        />
        <div v-if="modulo.video" class="alert theme-warning small mt-1 mb-0" role="note" data-drive>
          <div>
            Su Drive il video dev'essere visibile a chiunque abbia il link. Chi ha il link può
            vederlo e passarlo ad altri, anche fuori dal gruppo.
          </div>
        </div>
      </div>
      <div class="col-12">
        <AllegatiAvviso v-model="allegati" :assicura="assicura" />
      </div>
      <div class="col-12 md:col-6">
        <label class="form-label small" for="avv-dove">Per</label>
        <select
          id="avv-dove"
          v-model="modulo.dove"
          class="form-control form-control-sm"
          @change="adattaDestinatari"
        >
          <option v-for="d in luoghi" :key="d.chiave" :value="d.chiave">
            {{ d.nome }}
          </option>
        </select>
      </div>
      <div class="col-12 md:col-6">
        <span class="form-label small d-block" aria-hidden="true">A chi</span>
        <SceltaChip v-model="modulo.destinatari" :scelte="destinatariPossibili" etichetta="A chi" />
      </div>
      <div v-if="!pubblicato" class="col-12 md:col-6">
        <span class="form-label small d-block" aria-hidden="true">Quando pubblicarlo</span>
        <SceltaChip v-model="modulo.quando" :scelte="QUANDO" etichetta="Quando pubblicarlo" />
        <input
          v-if="modulo.quando === 'POI'"
          v-model="modulo.pubblica_il"
          type="datetime-local"
          class="form-control form-control-sm mt-1"
          aria-label="Giorno e ora di pubblicazione"
          :min="inLocale(new Date().toISOString())"
          required
        />
      </div>
      <div class="col-12 md:col-6">
        <label class="form-label small" for="avv-scade">Mostralo fino al</label>
        <input
          id="avv-scade"
          v-model="modulo.scade_il"
          type="date"
          :min="pubblicato ? undefined : oggi"
          class="form-control form-control-sm"
          required
        />
      </div>
      <div v-if="!pubblicato" class="col-12">
        <div class="form-field mb-0">
          <div class="switch">
            <input id="avv-email" v-model="modulo.invia_email" type="checkbox" role="switch" />
          </div>
          <label for="avv-email">Avvisa per email e con una notifica</label>
        </div>
        <p class="small fg-2 mt-1 mb-0">
          Partono quando l'avviso esce. Chi ha scelto di non riceverle lo trova solo in bacheca.
        </p>
      </div>
    </div>
    <div v-if="errore" class="alert theme-danger small mt-3 mb-0" role="alert">{{ errore }}</div>
    <div class="d-flex flex-wrap gap-3 mt-3">
      <button type="submit" class="btn btn-sm btn-solid theme-primary" :disabled="inCorso">
        {{ pubblicato ? 'Salva' : modulo.quando === 'POI' ? 'Pianifica' : 'Pubblica' }}
      </button>
      <button
        type="button"
        class="btn btn-sm btn-outline theme-primary"
        :disabled="inCorso"
        @click="mostraAnteprima"
      >
        Anteprima
      </button>
      <button
        v-if="!pubblicato"
        type="button"
        class="btn btn-sm btn-outline theme-primary"
        :disabled="inCorso"
        @click="salvaBozza"
      >
        Salva come bozza
      </button>
      <button type="button" class="btn btn-sm btn-link" :disabled="inCorso" @click="annulla">
        Annulla
      </button>
    </div>
    <section v-if="anteprima" ref="riquadro" class="mt-5" aria-label="Anteprima" data-anteprima>
      <div class="d-flex align-items-center gap-3 mb-1">
        <h2 class="h6 mb-0">Così lo vedranno gli altri</h2>
        <button type="button" class="btn btn-sm btn-link" @click="anteprima = null">
          Chiudi l'anteprima
        </button>
      </div>
      <SchedaAvviso :avviso="anteprima" />
    </section>
  </form>
</template>
