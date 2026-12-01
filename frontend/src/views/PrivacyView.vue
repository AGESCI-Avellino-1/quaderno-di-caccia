<script setup lang="ts">
import { onMounted, reactive, ref, watch } from 'vue'

import {
  api,
  filePrivacyFirmata,
  moduloPrivacyDaCompilare,
  type PrivacyFirmata,
  type PrivacyPersona,
} from '@/api/qdc'
import { useErrore } from '@/composables/useErrore'

// A member's privacy form (DEC-447): the adult fills in their own, the parents a minor's.
// The app gives it already filled in; it comes back signed, as a PDF or as photos of the
// pages (joined into one PDF by the server). The unit staff and the capigruppo open it,
// tick the consents of points b and c and mark it valid, or refuse it with a reason.
const props = defineProps<{ id: number }>()
const { errore, inCorso, esegui } = useErrore()
const privacy = ref<PrivacyPersona | null>(null)
const scelti = ref<File[]>([])
const esito = ref('')
const verifica = reactive({
  id: 0,
  foto: null as boolean | null,
  commerciale: null as boolean | null,
  motivo: '',
  rifiuta: false,
})

async function carica() {
  privacy.value = (await esegui(() => api.privacyPersona(props.id))) ?? privacy.value
}
onMounted(carica)
watch(() => props.id, carica)

function scegli(evento: Event) {
  scelti.value = Array.from((evento.target as HTMLInputElement).files ?? [])
}

async function invia() {
  if (!scelti.value.length) return
  const nuovo = await esegui(() => api.caricaPrivacyFirmata(props.id, scelti.value))
  if (!nuovo) return
  privacy.value = nuovo
  scelti.value = []
  esito.value = 'Modulo caricato: lo staff lo controllerà.'
}

function apriVerifica(f: PrivacyFirmata) {
  Object.assign(verifica, { id: f.id, foto: null, commerciale: null, motivo: '', rifiuta: false })
}

async function conferma() {
  const dati = verifica.rifiuta
    ? { valida: false, motivo: verifica.motivo }
    : { valida: true, consenso_foto: verifica.foto, consenso_commerciale: verifica.commerciale }
  const nuovo = await esegui(() => api.verificaPrivacy(verifica.id, dati))
  if (!nuovo) return
  privacy.value = nuovo
  verifica.id = 0
}

const data = (iso: string | null) => (iso ? new Date(iso).toLocaleDateString('it-IT') : '')
const sino = (v: boolean | null) => (v === null ? '' : v ? 'sì' : 'no')
</script>

<template>
  <section>
    <h1 class="h4 mb-3">Modulo privacy</h1>
    <div v-if="errore" class="alert theme-danger small" role="alert">{{ errore }}</div>
    <template v-if="privacy">
      <p>
        <span class="badge" :class="privacy.a_posto ? 'theme-success' : 'theme-warning'">{{
          privacy.testo
        }}</span>
      </p>

      <p v-if="!privacy.a_posto && privacy.cartacea === false" class="small" data-solo-digitale>
        I capi compilano la privacy online su BuonaStrada (gestione digitale): nessun modulo da
        caricare qui. Quando è fatta, la segnano i capigruppo nel censimento.
      </p>
      <section v-else-if="!privacy.a_posto" class="card card-body mb-5" data-da-compilare>
        <h2 class="h5">{{ privacy.tipo_nome }}</h2>
        <ol class="small mb-3">
          <li>
            Scarica il modulo<template v-if="privacy.compilato"
              >, già compilato con i dati che abbiamo</template
            >: <a :href="moduloPrivacyDaCompilare(id)">Scarica il modulo</a>.
          </li>
          <li>
            Controlla e completa i dati, poi firmalo{{
              privacy.tipo === 'MINORI' ? ' (entrambi i genitori, dove richiesto)' : ''
            }}.
          </li>
          <li>Caricalo qui: il PDF scansionato, oppure una foto per pagina.</li>
        </ol>
        <form class="d-flex flex-wrap gap-3 align-items-end" @submit.prevent="invia">
          <div>
            <label class="form-label small" for="privacy-file">Modulo firmato</label>
            <input
              id="privacy-file"
              class="form-control form-control-sm"
              type="file"
              accept="application/pdf,image/jpeg,image/png"
              multiple
              required
              @change="scegli"
            />
          </div>
          <button
            type="submit"
            class="btn btn-sm btn-solid theme-primary"
            :disabled="inCorso || !scelti.length"
          >
            Carica
          </button>
        </form>
        <p v-if="esito" class="alert theme-success small mt-3 mb-0" role="status">{{ esito }}</p>
        <p class="small fg-2 mt-3 mb-0">
          Se hai già compilato la privacy su BuonaStrada, non serve: avvisa lo staff.
        </p>
      </section>

      <section v-if="privacy.firmate.length" class="card card-body mb-5" data-firmate>
        <h2 class="h5">Moduli caricati</h2>
        <ul class="list-group">
          <li v-for="f in privacy.firmate" :key="f.id" class="list-group-item">
            <div class="d-flex flex-wrap align-items-center gap-3">
              <span>{{ f.tipo_nome }}, caricato il {{ data(f.caricata_il) }}</span>
              <span
                class="badge"
                :class="{
                  'theme-success': f.stato === 'VALIDA',
                  'theme-warning': f.stato === 'DA_VERIFICARE',
                  'theme-danger': f.stato === 'RIFIUTATA',
                }"
                >{{ f.stato_nome }}</span
              >
              <a
                v-if="privacy.puo_verificare"
                :href="filePrivacyFirmata(f.id)"
                target="_blank"
                rel="noopener"
                class="small"
                >Apri</a
              >
              <button
                v-if="privacy.puo_verificare && f.stato === 'DA_VERIFICARE' && verifica.id !== f.id"
                type="button"
                class="btn btn-sm btn-outline theme-primary"
                @click="apriVerifica(f)"
              >
                Verifica
              </button>
            </div>
            <p v-if="f.stato === 'RIFIUTATA'" class="small mb-0">Motivo: {{ f.motivo_rifiuto }}</p>
            <p v-if="f.stato === 'VALIDA'" class="small fg-2 mb-0">
              Verificato il {{ data(f.verificata_il)
              }}<template v-if="f.verificata_da"> da {{ f.verificata_da }}</template
              >; foto: {{ sino(f.consenso_foto) }}, usi commerciali:
              {{ sino(f.consenso_commerciale) }}.
            </p>
            <form
              v-if="verifica.id === f.id"
              class="border rounded p-5 mt-3"
              data-verifica
              @submit.prevent="conferma"
            >
              <div class="form-field mb-3">
                <input
                  id="privacy-rifiuta"
                  v-model="verifica.rifiuta"
                  type="checkbox"
                  class="check"
                />
                <label for="privacy-rifiuta">Il modulo non va bene</label>
              </div>
              <template v-if="verifica.rifiuta">
                <label class="form-label small" for="privacy-motivo"
                  >Perché (arriva a chi l'ha caricato)</label
                >
                <input
                  id="privacy-motivo"
                  v-model="verifica.motivo"
                  class="form-control form-control-sm mb-3"
                  maxlength="300"
                  required
                />
              </template>
              <template v-else>
                <fieldset class="mb-3">
                  <legend class="small">Consenso alle foto (punto b)</legend>
                  <div class="d-flex gap-5">
                    <div class="form-field mb-0">
                      <input
                        id="foto-si"
                        v-model="verifica.foto"
                        type="radio"
                        class="radio"
                        :value="true"
                        required
                      />
                      <label for="foto-si">Sì</label>
                    </div>
                    <div class="form-field mb-0">
                      <input
                        id="foto-no"
                        v-model="verifica.foto"
                        type="radio"
                        class="radio"
                        :value="false"
                      />
                      <label for="foto-no">No</label>
                    </div>
                  </div>
                </fieldset>
                <fieldset class="mb-3">
                  <legend class="small">Consenso agli usi commerciali (punto c)</legend>
                  <div class="d-flex gap-5">
                    <div class="form-field mb-0">
                      <input
                        id="comm-si"
                        v-model="verifica.commerciale"
                        type="radio"
                        class="radio"
                        :value="true"
                        required
                      />
                      <label for="comm-si">Sì</label>
                    </div>
                    <div class="form-field mb-0">
                      <input
                        id="comm-no"
                        v-model="verifica.commerciale"
                        type="radio"
                        class="radio"
                        :value="false"
                      />
                      <label for="comm-no">No</label>
                    </div>
                  </div>
                </fieldset>
              </template>
              <div class="d-flex flex-wrap gap-3">
                <button
                  type="submit"
                  class="btn btn-sm btn-solid theme-primary"
                  :disabled="inCorso"
                >
                  {{ verifica.rifiuta ? 'Rifiuta' : 'Segna valido' }}
                </button>
                <button type="button" class="btn btn-sm btn-link" @click="verifica.id = 0">
                  Annulla
                </button>
              </div>
            </form>
          </li>
        </ul>
      </section>
    </template>
  </section>
</template>
