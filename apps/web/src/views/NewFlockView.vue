<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { apiRequest } from '@/services/api'
import type { FieldFarm } from '@/types/api'

const router = useRouter()
const farms = ref<FieldFarm[]>([])
const farmDetail = ref<FieldFarm | null>(null)
const selectedFarmId = ref('')
const loading = ref(true)
const submitting = ref(false)
const error = ref<string | null>(null)

const form = reactive({
  poultry_house_id: '',
  code: '',
  production_type: 'BROILER',
  sex: 'MIXED',
  genetic_line: 'Cobb',
  placed_at: new Date().toISOString().slice(0, 10),
  placement_time: '',
  hatch_date: '',
  expected_withdrawal_date: '',
  initial_bird_count: 30000,
  received_bird_count: 30000 as number | null,
  initial_average_weight_g: 42 as number | null,
  initial_feed_stock_kg: null as number | null,
  breeder_farm: '',
  breeder_flock: '',
  hatchery: '',
  source_location: '',
  transport_reference: '',
  driver_name: '',
  vehicle_description: '',
  vehicle_plate: '',
  transport_mortality: 0,
  litter_type: '',
  litter_condition: '',
  notes: '',
  status: 'ACTIVE',
})

const houses = computed(() => farmDetail.value?.houses ?? [])

watch(selectedFarmId, async (farmId) => {
  form.poultry_house_id = ''
  farmDetail.value = null
  if (!farmId) return
  try {
    farmDetail.value = await apiRequest<FieldFarm>(`/field/farms/${farmId}`)
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : 'Não foi possível carregar os aviários.'
  }
})

function nullable(value: string): string | null {
  const normalized = value.trim()
  return normalized || null
}

async function submit(): Promise<void> {
  if (!form.poultry_house_id) {
    error.value = 'Selecione o aviário que receberá o lote.'
    return
  }
  submitting.value = true
  error.value = null
  try {
    const payload = {
      ...form,
      placement_time: form.placement_time || null,
      hatch_date: form.hatch_date || null,
      expected_withdrawal_date: form.expected_withdrawal_date || null,
      genetic_line: nullable(form.genetic_line),
      breeder_farm: nullable(form.breeder_farm),
      breeder_flock: nullable(form.breeder_flock),
      hatchery: nullable(form.hatchery),
      source_location: nullable(form.source_location),
      transport_reference: nullable(form.transport_reference),
      driver_name: nullable(form.driver_name),
      vehicle_description: nullable(form.vehicle_description),
      vehicle_plate: nullable(form.vehicle_plate),
      litter_type: nullable(form.litter_type),
      litter_condition: nullable(form.litter_condition),
      notes: nullable(form.notes),
    }
    const created = await apiRequest<{ id: string }>('/field/flocks', {
      method: 'POST',
      body: JSON.stringify(payload),
    })
    await router.push(`/flocks/${created.id}`)
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : 'Não foi possível cadastrar o lote.'
  } finally {
    submitting.value = false
  }
}

onMounted(async () => {
  try {
    farms.value = await apiRequest<FieldFarm[]>('/field/farms')
    if (farms.value.length === 1) selectedFarmId.value = farms.value[0]?.id ?? ''
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : 'Não foi possível carregar as granjas.'
  } finally {
    loading.value = false
  }
})
</script>

<template>
  <section>
    <header class="page-heading">
      <p class="eyebrow">Início do ciclo produtivo</p>
      <h1>Cadastrar novo lote</h1>
      <p>Registre a identificação, a origem e os dados de alojamento. O cronograma inicial será criado automaticamente.</p>
    </header>

    <p v-if="loading" role="status">Carregando estrutura...</p>
    <form v-else class="form-stack" @submit.prevent="submit">
      <p v-if="error" class="error-message" role="alert">{{ error }}</p>

      <article class="panel">
        <div class="panel__heading"><h2>Localização e identificação</h2><p>Onde o lote será alojado e como será identificado.</p></div>
        <div class="form-grid form-grid--two">
          <div class="field">
            <label for="farm">Granja</label>
            <select id="farm" v-model="selectedFarmId" required>
              <option value="">Selecione</option>
              <option v-for="farm in farms" :key="farm.id" :value="farm.id">{{ farm.name }} — {{ farm.city }}/{{ farm.state }}</option>
            </select>
          </div>
          <div class="field">
            <label for="house">Aviário</label>
            <select id="house" v-model="form.poultry_house_id" required :disabled="!selectedFarmId">
              <option value="">Selecione</option>
              <option v-for="house in houses" :key="house.id" :value="house.id">{{ house.name }} · capacidade {{ house.capacity ?? 'não informada' }}</option>
            </select>
          </div>
          <div class="field"><label for="code">Código do lote</label><input id="code" v-model.trim="form.code" required maxlength="80" placeholder="Ex.: 2026-014" /></div>
          <div class="field"><label for="line">Linhagem</label><input id="line" v-model.trim="form.genetic_line" placeholder="Cobb, Ross, Hubbard..." /></div>
          <div class="field">
            <label for="sex">Sexo</label>
            <select id="sex" v-model="form.sex"><option value="MALE">Macho</option><option value="FEMALE">Fêmea</option><option value="MIXED">Misto</option></select>
          </div>
          <div class="field"><label for="status">Situação inicial</label><select id="status" v-model="form.status"><option value="PLANNED">Planejado</option><option value="PLACEMENT_PENDING">Aguardando alojamento</option><option value="ACTIVE">Ativo</option></select></div>
        </div>
      </article>

      <article class="panel">
        <div class="panel__heading"><h2>Alojamento</h2><p>Quantidade recebida, datas e condição inicial.</p></div>
        <div class="form-grid form-grid--two">
          <div class="field"><label for="placed-at">Data do alojamento</label><input id="placed-at" v-model="form.placed_at" type="date" required /></div>
          <div class="field"><label for="placed-time">Horário</label><input id="placed-time" v-model="form.placement_time" type="time" /></div>
          <div class="field"><label for="hatch-date">Data de eclosão</label><input id="hatch-date" v-model="form.hatch_date" type="date" /></div>
          <div class="field"><label for="withdrawal-date">Retirada prevista</label><input id="withdrawal-date" v-model="form.expected_withdrawal_date" type="date" /></div>
          <div class="field"><label for="received">Aves recebidas</label><input id="received" v-model.number="form.received_bird_count" type="number" min="1" /></div>
          <div class="field"><label for="placed-count">Aves alojadas</label><input id="placed-count" v-model.number="form.initial_bird_count" type="number" min="1" required /></div>
          <div class="field"><label for="transport-mortality">Mortalidade no transporte</label><input id="transport-mortality" v-model.number="form.transport_mortality" type="number" min="0" /></div>
          <div class="field"><label for="initial-weight">Peso médio inicial (g)</label><input id="initial-weight" v-model.number="form.initial_average_weight_g" type="number" min="1" step="0.01" /></div>
          <div class="field"><label for="initial-feed">Estoque inicial de ração (kg)</label><input id="initial-feed" v-model.number="form.initial_feed_stock_kg" type="number" min="0" step="0.001" /></div>
          <div class="field"><label for="litter-type">Tipo de cama</label><input id="litter-type" v-model.trim="form.litter_type" placeholder="Maravalha, casca de arroz..." /></div>
          <div class="field"><label for="litter-condition">Condição da cama</label><input id="litter-condition" v-model.trim="form.litter_condition" /></div>
        </div>
      </article>

      <article class="panel">
        <div class="panel__heading"><h2>Origem das aves</h2><p>Rastreabilidade do matrizeiro ao aviário.</p></div>
        <div class="form-grid form-grid--two">
          <div class="field"><label for="breeder-farm">Matrizeiro</label><input id="breeder-farm" v-model.trim="form.breeder_farm" /></div>
          <div class="field"><label for="breeder-flock">Lote de matrizes</label><input id="breeder-flock" v-model.trim="form.breeder_flock" /></div>
          <div class="field"><label for="hatchery">Incubatório</label><input id="hatchery" v-model.trim="form.hatchery" /></div>
          <div class="field"><label for="source-location">Local de origem</label><input id="source-location" v-model.trim="form.source_location" /></div>
          <div class="field"><label for="transport-ref">Referência do transporte</label><input id="transport-ref" v-model.trim="form.transport_reference" /></div>
          <div class="field"><label for="driver">Motorista</label><input id="driver" v-model.trim="form.driver_name" /></div>
          <div class="field"><label for="vehicle">Veículo</label><input id="vehicle" v-model.trim="form.vehicle_description" /></div>
          <div class="field"><label for="plate">Placa</label><input id="plate" v-model.trim="form.vehicle_plate" maxlength="20" /></div>
        </div>
      </article>

      <article class="panel">
        <div class="panel__heading"><h2>Observações do alojamento</h2><p>Inclua apenas informações que ajudem no acompanhamento inicial do lote.</p></div>
        <div class="field"><label for="notes">Observações</label><textarea id="notes" v-model.trim="form.notes" /></div>
      </article>

      <div class="sticky-actions">
        <RouterLink class="button button--secondary" to="/farms">Cancelar</RouterLink>
        <button class="button" type="submit" :disabled="submitting">{{ submitting ? 'Cadastrando...' : 'Cadastrar lote e criar cronograma' }}</button>
      </div>
    </form>
  </section>
</template>
