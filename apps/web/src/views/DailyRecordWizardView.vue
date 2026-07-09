<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ApiError, apiRequest } from '@/services/api'
import { enqueueDailyRecord, loadDraft, removeDraft, saveDraft } from '@/services/offline-db'
import { useConnectivityStore } from '@/stores/connectivity'
import type { DailyRecord, DailyRecordPayload, Flock } from '@/types/api'

const router = useRouter()
const connectivity = useConnectivityStore()
const flocks = ref<Flock[]>([])
const step = ref(0)
const loading = ref(true)
const submitting = ref(false)
const error = ref<string | null>(null)
const submitted = ref(false)
const draftKey = 'active-daily-record'

const form = reactive({
  flockId: '',
  recordDate: new Date().toISOString().slice(0, 10),
  mortality: 0,
  culls: 0,
})

const selectedFlock = computed(() => flocks.value.find((flock) => flock.id === form.flockId) ?? null)
const birdAge = computed(() => {
  if (!selectedFlock.value) return 0
  const placed = new Date(`${selectedFlock.value.placed_at}T12:00:00`)
  const record = new Date(`${form.recordDate}T12:00:00`)
  return Math.max(0, Math.floor((record.getTime() - placed.getTime()) / 86_400_000))
})
const steps = ['Lote e data', 'Mortalidade', 'Refugagem', 'Revisão']
const currentTitle = computed(() => steps[step.value] ?? '')

function increment(field: 'mortality' | 'culls', amount: number): void {
  form[field] = Math.max(0, form[field] + amount)
}

function validateCurrentStep(): boolean {
  error.value = null
  if (step.value === 0 && !selectedFlock.value) error.value = 'Selecione o lote para continuar.'
  if (form.mortality < 0 || form.culls < 0) error.value = 'Os valores não podem ser negativos.'
  return error.value === null
}

function next(): void {
  if (!validateCurrentStep()) return
  step.value = Math.min(steps.length - 1, step.value + 1)
}

function back(): void {
  error.value = null
  step.value = Math.max(0, step.value - 1)
}

function payload(): DailyRecordPayload {
  const flock = selectedFlock.value
  if (!flock) throw new Error('Lote não selecionado.')
  const clientId = crypto.randomUUID()
  return {
    flock_id: flock.id,
    poultry_house_id: flock.poultry_house_id,
    record_date: form.recordDate,
    mortality_count: form.mortality,
    cull_count: form.culls,
    source: 'APP',
    confirmation_status: 'CONFIRMED',
    client_generated_id: clientId,
    idempotency_key: `app:${clientId}`,
  }
}

async function submit(): Promise<void> {
  if (!validateCurrentStep()) return
  submitting.value = true
  error.value = null
  const record = payload()
  try {
    if (!navigator.onLine) {
      await enqueueDailyRecord(record)
    } else {
      try {
        await apiRequest<DailyRecord>('/daily-records', { method: 'POST', body: JSON.stringify(record) })
      } catch (caught) {
        if (caught instanceof ApiError && caught.status < 500) throw caught
        await enqueueDailyRecord(record)
      }
    }
    await removeDraft(draftKey)
    await connectivity.refreshPending()
    submitted.value = true
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : 'Não foi possível salvar o registro.'
  } finally {
    submitting.value = false
  }
}

async function persistDraft(): Promise<void> {
  if (submitted.value) return
  await saveDraft(draftKey, {
    flock_id: form.flockId,
    record_date: form.recordDate,
    mortality_count: form.mortality,
    cull_count: form.culls,
  })
}

watch(form, () => void persistDraft(), { deep: true })

onMounted(async () => {
  try {
    flocks.value = await apiRequest<Flock[]>('/operations/flocks')
    const draft = await loadDraft(draftKey)
    if (draft) {
      form.flockId = draft.flock_id ?? ''
      form.recordDate = draft.record_date ?? form.recordDate
      form.mortality = draft.mortality_count ?? 0
      form.culls = draft.cull_count ?? 0
    } else if (flocks.value.length === 1) {
      form.flockId = flocks.value[0]?.id ?? ''
    }
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : 'Não foi possível carregar os lotes.'
  } finally {
    loading.value = false
  }
})
</script>

<template>
  <section class="worker-flow">
    <header class="page-heading">
      <p class="eyebrow">Registro de hoje</p>
      <h1>Mortalidade e refugagem</h1>
      <p>São apenas dois números. Informe zero quando não houver mortes ou refugagem.</p>
    </header>

    <article v-if="submitted" class="panel worker-confirmation" role="status">
      <h2>Registro salvo</h2>
      <p v-if="connectivity.online && connectivity.pending === 0" class="success-message">
        As informações foram enviadas para a plataforma.
      </p>
      <p v-else class="warning-message">
        O registro ficou guardado neste aparelho e será enviado quando a conexão retornar.
      </p>
      <div class="actions">
        <button type="button" class="button" @click="router.push('/')">Voltar ao meu lote</button>
        <button type="button" class="button button--secondary" @click="submitted = false; step = 0">Fazer outro registro</button>
      </div>
    </article>

    <article v-else class="panel worker-card">
      <p v-if="loading" role="status">Carregando lote...</p>
      <template v-else>
        <div class="progress" :aria-label="`Etapa ${step + 1} de ${steps.length}`">
          <span v-for="(_, index) in steps" :key="index" :class="{ active: index <= step }"></span>
        </div>
        <h2>{{ currentTitle }}</h2>

        <div v-if="step === 0" class="form-grid">
          <div class="field">
            <label for="flock">Lote</label>
            <select id="flock" v-model="form.flockId" required>
              <option value="" disabled>Selecione</option>
              <option v-for="flock in flocks" :key="flock.id" :value="flock.id">
                {{ flock.farm_name }} — {{ flock.poultry_house_name }} — {{ flock.code }}
              </option>
            </select>
          </div>
          <div class="field">
            <label for="record-date">Data</label>
            <input id="record-date" v-model="form.recordDate" type="date" required />
          </div>
        </div>

        <div v-else-if="step === 1" class="field worker-number-field">
          <label for="mortality">Quantas aves morreram?</label>
          <div class="stepper">
            <button type="button" aria-label="Diminuir mortalidade" @click="increment('mortality', -1)">−</button>
            <input id="mortality" v-model.number="form.mortality" type="number" inputmode="numeric" min="0" />
            <button type="button" aria-label="Aumentar mortalidade" @click="increment('mortality', 1)">+</button>
          </div>
          <small>Se não morreu nenhuma ave, mantenha 0.</small>
        </div>

        <div v-else-if="step === 2" class="field worker-number-field">
          <label for="culls">Quantas aves foram refugadas?</label>
          <div class="stepper">
            <button type="button" aria-label="Diminuir refugagem" @click="increment('culls', -1)">−</button>
            <input id="culls" v-model.number="form.culls" type="number" inputmode="numeric" min="0" />
            <button type="button" aria-label="Aumentar refugagem" @click="increment('culls', 1)">+</button>
          </div>
          <small>Se não houve refugagem, mantenha 0.</small>
        </div>

        <dl v-else class="review-list">
          <div><dt>Granja</dt><dd>{{ selectedFlock?.farm_name }}</dd></div>
          <div><dt>Aviário e lote</dt><dd>{{ selectedFlock?.poultry_house_name }} · {{ selectedFlock?.code }}</dd></div>
          <div><dt>Data e idade</dt><dd>{{ new Date(`${form.recordDate}T12:00:00`).toLocaleDateString('pt-BR') }} · {{ birdAge }} dias</dd></div>
          <div><dt>Mortalidade</dt><dd>{{ form.mortality }} ave(s)</dd></div>
          <div><dt>Refugagem</dt><dd>{{ form.culls }} ave(s)</dd></div>
        </dl>

        <p v-if="error" class="error-message" role="alert">{{ error }}</p>
        <div class="actions worker-actions">
          <button v-if="step > 0" type="button" class="button button--secondary" @click="back">Voltar</button>
          <button v-if="step < steps.length - 1" type="button" class="button" @click="next">Continuar</button>
          <button v-else type="button" class="button" :disabled="submitting" @click="submit">
            {{ submitting ? 'Salvando...' : 'Confirmar registro' }}
          </button>
        </div>
      </template>
    </article>
  </section>
</template>
