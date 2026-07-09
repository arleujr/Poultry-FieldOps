<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { apiRequest } from '@/services/api'
import type { FieldFlock } from '@/types/api'

const flocks = ref<FieldFlock[]>([])
const loading = ref(true)
const saving = ref(false)
const error = ref<string | null>(null)
const success = ref<string | null>(null)

const form = reactive({
  flock_id: '',
  measurement_date: new Date().toISOString().slice(0, 10),
  sample_size: 100,
  average_weight_g: null as number | null,
  notes: '',
})

const selectedFlock = computed(() => flocks.value.find((item) => item.id === form.flock_id) ?? null)
const age = computed(() => {
  if (!selectedFlock.value) return 0
  const placed = new Date(`${selectedFlock.value.placed_at}T12:00:00`)
  const measured = new Date(`${form.measurement_date}T12:00:00`)
  return Math.max(0, Math.floor((measured.getTime() - placed.getTime()) / 86_400_000))
})

async function submit(): Promise<void> {
  if (!form.flock_id || !form.average_weight_g || form.average_weight_g <= 0) {
    error.value = 'Selecione o lote e informe o peso médio.'
    return
  }
  saving.value = true
  error.value = null
  success.value = null
  try {
    await apiRequest(`/field/flocks/${form.flock_id}/weights`, {
      method: 'POST',
      body: JSON.stringify({
        measurement_date: form.measurement_date,
        average_weight_g: form.average_weight_g,
        sample_size: form.sample_size,
        method: 'Pesagem amostral realizada pelo granjeiro',
        notes: form.notes.trim() || null,
        source: 'APP',
      }),
    })
    success.value = 'Pesagem registrada. O resultado já está disponível para o técnico.'
    form.average_weight_g = null
    form.notes = ''
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : 'Não foi possível registrar a pesagem.'
  } finally {
    saving.value = false
  }
}

onMounted(async () => {
  try {
    flocks.value = await apiRequest<FieldFlock[]>('/field/flocks?status=ACTIVE')
    if (flocks.value.length === 1) form.flock_id = flocks.value[0]?.id ?? ''
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : 'Não foi possível carregar o lote.'
  } finally {
    loading.value = false
  }
})
</script>

<template>
  <section class="worker-flow">
    <header class="page-heading">
      <p class="eyebrow">Pesagem programada</p>
      <h1>Registrar pesagem</h1>
      <p>Informe o tamanho da amostra e o peso médio encontrado.</p>
    </header>

    <p v-if="loading" role="status">Carregando lote...</p>
    <form v-else class="panel worker-card form-stack" @submit.prevent="submit">
      <div class="field">
        <label for="weight-flock">Lote</label>
        <select id="weight-flock" v-model="form.flock_id" required>
          <option value="">Selecione</option>
          <option v-for="flock in flocks" :key="flock.id" :value="flock.id">
            {{ flock.farm_name }} — {{ flock.poultry_house_name }} — {{ flock.code }}
          </option>
        </select>
      </div>

      <div class="form-grid form-grid--two">
        <div class="field">
          <label for="weight-date">Data</label>
          <input id="weight-date" v-model="form.measurement_date" type="date" required />
          <small v-if="selectedFlock">Idade calculada: {{ age }} dias.</small>
        </div>
        <div class="field">
          <label for="sample-size">Aves pesadas</label>
          <input id="sample-size" v-model.number="form.sample_size" type="number" inputmode="numeric" min="1" required />
        </div>
      </div>

      <div class="field worker-number-field">
        <label for="average-weight">Peso médio em gramas</label>
        <input id="average-weight" v-model.number="form.average_weight_g" type="number" inputmode="decimal" min="1" step="0.1" placeholder="Ex.: 1036" required />
      </div>

      <div class="field">
        <label for="weight-notes">Observação <span class="muted">(opcional)</span></label>
        <textarea id="weight-notes" v-model.trim="form.notes" maxlength="2000" placeholder="Ex.: pesagem realizada em diferentes pontos do aviário." />
      </div>

      <p v-if="success" class="success-message" role="status">{{ success }}</p>
      <p v-if="error" class="error-message" role="alert">{{ error }}</p>
      <button class="button" :disabled="saving">{{ saving ? 'Salvando...' : 'Confirmar pesagem' }}</button>
    </form>
  </section>
</template>
