<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'

import { api, type MieListe } from '@/api/qdc'
import { useErrore } from '@/composables/useErrore'
import { STATI_LISTA } from '@/navigazione/mailingList'

// One's own mailing lists (DEC-558): which address, with or without the emails, leaving and
// coming back. Nothing to show to who is in none.
const { errore, inCorso, esegui } = useErrore()
const mie = ref<MieListe | null>(null)
const modulo = reactive({ indirizzo: '', ripeti: '', riceve: true })
const esito = ref('')
const uscita = ref<number | null>(null)

const nuovo = computed(() => modulo.indirizzo.trim().toLowerCase())
const cambiato = computed(
  () => nuovo.value !== '' && nuovo.value !== mie.value?.indirizzo.toLowerCase(),
)
const legge = computed(() => mie.value?.liste.some((l) => l.puo_uscire) ?? false)

function riempi(dati: MieListe) {
  mie.value = dati
  Object.assign(modulo, {
    indirizzo: dati.origine === 'APP' ? '' : dati.indirizzo,
    ripeti: '',
    riceve: dati.riceve,
  })
}
onMounted(async () => {
  const dati = await esegui(() => api.mieListe())
  if (dati) riempi(dati)
})

async function fai(azione: () => Promise<MieListe>, detto: string) {
  esito.value = ''
  const dati = await esegui(azione)
  if (!dati) return
  riempi(dati)
  uscita.value = null
  esito.value = detto
}

async function salva() {
  if (cambiato.value && modulo.ripeti.trim().toLowerCase() !== nuovo.value) {
    esito.value = ''
    errore.value = "I due indirizzi non sono uguali: riscrivi l'email anche nella seconda casella."
    return
  }
  const scritto = nuovo.value
  await fai(
    () => api.scegliMieListe(nuovo.value, modulo.riceve),
    'Salvato. I gruppi si aggiornano entro qualche minuto.',
  )
  if (esito.value && mie.value?.in_attesa && mie.value.in_attesa === scritto) {
    esito.value = `Salvato. Il nuovo indirizzo vale quando apri il link che abbiamo mandato a ${scritto}.`
  }
}
</script>

<template>
  <section v-if="mie?.liste.length" class="mb-7" data-mie-liste>
    <h2 class="h5 mb-1">Le mailing list</h2>
    <p class="fg-2 small">
      Sono gruppi Google: ricevi le email del gruppo scout e puoi aprire le cartelle di foto e video
      condivise con il gruppo. Per aprirle serve un account Google con questo indirizzo.
    </p>
    <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>
    <div v-if="esito" class="alert theme-success small" role="status">
      <div>{{ esito }}</div>
    </div>
    <div class="card card-body">
      <ul class="list-unstyled">
        <li v-for="l in mie.liste" :key="l.id" class="mb-3">
          <strong>{{ l.nome }}</strong>
          <span class="small fg-2 text-break"> · {{ l.indirizzo }}</span>
          <div class="small">
            {{ l.stato === 'USCITO' ? 'Ne sei fuori, per tua scelta' : STATI_LISTA[l.stato] }}
          </div>
          <template v-if="l.puo_uscire">
            <button
              v-if="l.stato === 'USCITO'"
              type="button"
              class="btn btn-sm btn-outline theme-primary mt-1"
              :disabled="inCorso"
              @click="fai(() => api.esciORientraLista(l.id, 'rientra'), 'Sei di nuovo nel gruppo.')"
            >
              Rientra
            </button>
            <button
              v-else-if="uscita !== l.id"
              type="button"
              class="btn btn-link btn-sm p-0"
              @click="uscita = l.id"
            >
              Esci da questa mailing list
            </button>
            <div v-else class="mt-1">
              <p class="small mb-3">
                Non riceverai più le email e non aprirai più le cartelle di foto e video di questo
                gruppo. Se vuoi solo meno email, spegni l'interruttore qui sotto.
              </p>
              <button
                type="button"
                class="btn btn-sm btn-solid theme-danger"
                :disabled="inCorso"
                @click="
                  fai(() => api.esciORientraLista(l.id, 'esci'), 'Fatto: sei fuori dal gruppo.')
                "
              >
                Esci
              </button>
              <button type="button" class="btn btn-sm btn-link" @click="uscita = null">
                Annulla
              </button>
            </div>
          </template>
        </li>
      </ul>
      <form @submit.prevent="salva">
        <p class="small mb-3">
          Indirizzo usato:
          <strong class="text-break">{{ mie.indirizzo || 'nessuno' }}</strong><template
            v-if="mie.origine === 'ASSISTENZA'"
          >
            (scritto per te dai capigruppo o dall'amministratore tecnico)</template
          >
        </p>
        <div v-if="mie.in_attesa" class="alert theme-warning small" data-in-attesa>
          <div>
            <strong class="text-break">{{ mie.in_attesa }}</strong> è da confermare: apri il link
            che abbiamo mandato lì. Fino ad allora resta l'indirizzo di prima. Se il link è scaduto
            o non arriva, riscrivi l'email qui sotto.
            <button
              type="button"
              class="btn btn-link btn-sm p-0"
              :disabled="inCorso"
              @click="fai(() => api.annullaIndirizzoListe(), 'Fatto: resta l\'indirizzo di prima.')"
            >
              Lascia l'indirizzo di prima
            </button>
          </div>
        </div>
        <div class="row g-3">
          <div class="col-12 md:col-6">
            <label for="liste-indirizzo" class="form-label small">
              Un'altra email, solo per le mailing list
            </label>
            <input
              id="liste-indirizzo"
              v-model="modulo.indirizzo"
              type="email"
              class="form-control form-control-sm"
              autocomplete="email"
              :placeholder="mie.indirizzo_app"
            />
            <div class="form-text">Vuota: quella della tua scheda.</div>
          </div>
          <div v-if="cambiato" class="col-12 md:col-6">
            <label for="liste-ripeti" class="form-label small">Riscrivila per controllo</label>
            <input
              id="liste-ripeti"
              v-model="modulo.ripeti"
              type="email"
              class="form-control form-control-sm"
              autocomplete="off"
            />
          </div>
        </div>
        <div v-if="legge" class="form-field mt-3">
          <div class="switch">
            <input id="liste-riceve" v-model="modulo.riceve" type="checkbox" role="switch" />
          </div>
          <label for="liste-riceve">
            Ricevi le email (spento, resti nel gruppo solo per foto e video)
          </label>
        </div>
        <button type="submit" class="btn btn-sm btn-solid theme-primary mt-3" :disabled="inCorso">
          Salva
        </button>
      </form>
      <div v-if="mie.puo_buonastrada" class="mt-5">
        <p class="small mb-1">
          Questa email vale solo per le mailing list. Se vuoi, diventa anche quella della tua scheda
          e di BuonaStrada.
        </p>
        <button
          type="button"
          class="btn btn-sm btn-outline theme-primary"
          :disabled="inCorso"
          @click="
            fai(
              () => api.indirizzoListeInBuonaStrada(),
              'Fatto: i capigruppo la manderanno a BuonaStrada.',
            )
          "
        >
          Usala anche per la scheda e BuonaStrada
        </button>
      </div>
    </div>
  </section>
</template>
