<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import EmptyState from '@/components/EmptyState.vue'
import { apiRequest } from '@/services/api'
import { optimizeImageForUpload, formatFileSize } from '@/services/media'
import { useAuthStore } from '@/stores/auth'
import type { Farm, Flock, Occurrence } from '@/types/api'

const auth = useAuthStore()
const occurrences = ref<Occurrence[]>([])
const farms = ref<Farm[]>([])
const flocks = ref<Flock[]>([])
const loading = ref(true)
const saving = ref(false)
const workingId = ref<string | null>(null)
const error = ref<string | null>(null)
const success = ref<string | null>(null)
const showForm = ref(auth.hasRole('FARM_WORKER'))
const selectedFile = ref<File | null>(null)
const originalFileSize = ref<number | null>(null)
const preparingFile = ref(false)
const commentText = reactive<Record<string, string>>({})
const form = reactive({ farmId: '', flockId: '', category: 'birds', description: '' })

const isFarmWorker = computed(() => auth.hasRole('FARM_WORKER'))
const canRespond = computed(() => auth.hasRole('ADMIN', 'MANAGER', 'TECHNICIAN'))
const filteredFlocks = computed(() => flocks.value.filter((flock) => flock.farm_id === form.farmId))

function categoryLabel(value: Occurrence['category']): string {
  return { birds: 'Aves', feed: 'Ração', equipment: 'Equipamento', other: 'Outro' }[value]
}

function statusLabel(value: string): string {
  return {
    OPEN: 'Aberta',
    AWAITING_TECHNICIAN: 'Aguardando retorno do técnico',
    AWAITING_FARM_WORKER: 'Aguardando informação da granja',
    VISIT_SCHEDULED: 'Visita programada',
    IN_PROGRESS: 'Em atendimento',
    RESOLVED: 'Resolvida',
    CLOSED: 'Encerrada',
    REOPENED: 'Reaberta',
  }[value] ?? value.replace(/_/g, ' ').toLocaleLowerCase('pt-BR')
}

async function load(): Promise<void> {
  loading.value = true
  error.value = null
  try {
    const [occurrenceRows, farmRows, flockRows] = await Promise.all([
      apiRequest<Occurrence[]>('/occurrences'),
      apiRequest<Farm[]>('/operations/farms'),
      apiRequest<Flock[]>('/operations/flocks'),
    ])
    occurrences.value = occurrenceRows
    farms.value = farmRows
    flocks.value = flockRows
    if (farmRows.length === 1 && !form.farmId && farmRows[0]) form.farmId = farmRows[0].id
    const scopedFlocks = flockRows.filter((item) => item.farm_id === form.farmId)
    if (scopedFlocks.length === 1 && !form.flockId && scopedFlocks[0]) form.flockId = scopedFlocks[0].id
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : 'Não foi possível carregar os relatos.'
  } finally {
    loading.value = false
  }
}

async function handleFile(event: Event): Promise<void> {
  const file = (event.target as HTMLInputElement).files?.[0] ?? null
  selectedFile.value = null
  originalFileSize.value = file?.size ?? null
  if (!file) return
  preparingFile.value = true
  error.value = null
  try {
    selectedFile.value = file.type.startsWith('image/') ? await optimizeImageForUpload(file) : file
  } catch {
    selectedFile.value = file
    error.value = 'A fotografia não pôde ser otimizada. O arquivo original será enviado.'
  } finally {
    preparingFile.value = false
  }
}

async function createOccurrence(): Promise<void> {
  saving.value = true
  error.value = null
  success.value = null
  try {
    const selectedFlock = flocks.value.find((item) => item.id === form.flockId)
    const created = await apiRequest<{ id: string }>('/occurrences', {
      method: 'POST',
      body: JSON.stringify({
        farm_id: form.farmId,
        poultry_house_id: selectedFlock?.poultry_house_id ?? null,
        flock_id: form.flockId || null,
        category: form.category,
        description: form.description,
        source: 'APP',
      }),
    })
    if (selectedFile.value) {
      const body = new FormData()
      body.append('file', selectedFile.value)
      await apiRequest(`/occurrences/${created.id}/media`, { method: 'POST', body })
    }
    success.value = 'Problema informado ao técnico responsável.'
    form.category = 'birds'
    form.description = ''
    selectedFile.value = null
    originalFileSize.value = null
    showForm.value = false
    await load()
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : 'Não foi possível enviar o relato.'
  } finally {
    saving.value = false
  }
}

async function respond(item: Occurrence): Promise<void> {
  const body = commentText[item.id]?.trim()
  if (!body) return
  workingId.value = item.id
  error.value = null
  try {
    await apiRequest(`/occurrences/${item.id}/comments`, {
      method: 'POST',
      body: JSON.stringify({ body, visibility: 'FARM_WORKER' }),
    })
    if (['AWAITING_TECHNICIAN', 'OPEN', 'REOPENED'].includes(item.status)) {
      await apiRequest(`/occurrences/${item.id}/status`, {
        method: 'PATCH',
        body: JSON.stringify({
          status: 'AWAITING_FARM_WORKER',
          reason: 'Resposta compartilhada com o responsável da granja.',
        }),
      })
    }
    commentText[item.id] = ''
    success.value = 'Resposta enviada ao granjeiro.'
    await load()
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : 'Não foi possível responder.'
  } finally {
    workingId.value = null
  }
}

async function changeStatus(item: Occurrence, nextStatus: string, reason: string): Promise<void> {
  if (!window.confirm('Confirma esta alteração?')) return
  workingId.value = item.id
  error.value = null
  try {
    await apiRequest(`/occurrences/${item.id}/status`, {
      method: 'PATCH',
      body: JSON.stringify({ status: nextStatus, reason }),
    })
    success.value = 'Situação atualizada.'
    await load()
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : 'Não foi possível atualizar o relato.'
  } finally {
    workingId.value = null
  }
}

onMounted(load)
</script>

<template>
  <section>
    <header class="page-heading page-heading--with-action">
      <div>
        <p class="eyebrow">Comunicação de campo</p>
        <h1>{{ isFarmWorker ? 'Informar um problema' : 'Relatos das granjas' }}</h1>
        <p v-if="isFarmWorker">Descreva apenas o que foi observado. Uma foto ou um áudio pode ajudar o técnico.</p>
        <p v-else>Acompanhe relatos, responda ao granjeiro e registre o andamento do atendimento.</p>
      </div>
      <button v-if="!isFarmWorker" type="button" class="button button--secondary" @click="load">Atualizar</button>
    </header>

    <div v-if="isFarmWorker" class="actions" style="margin-bottom: 1rem">
      <button type="button" class="button" @click="showForm = !showForm">{{ showForm ? 'Fechar' : 'Informar novo problema' }}</button>
    </div>

    <form v-if="showForm" class="panel form-grid" @submit.prevent="createOccurrence">
      <div class="form-grid form-grid--two">
        <div class="field">
          <label for="occurrence-farm">Granja</label>
          <select id="occurrence-farm" v-model="form.farmId" required @change="form.flockId = ''">
            <option value="" disabled>Selecione</option>
            <option v-for="farm in farms" :key="farm.id" :value="farm.id">{{ farm.name }}</option>
          </select>
        </div>
        <div class="field">
          <label for="occurrence-flock">Lote</label>
          <select id="occurrence-flock" v-model="form.flockId" required>
            <option value="" disabled>Selecione</option>
            <option v-for="flock in filteredFlocks" :key="flock.id" :value="flock.id">{{ flock.poultry_house_name }} — {{ flock.code }}</option>
          </select>
        </div>
      </div>

      <fieldset class="choice-fieldset">
        <legend>Com o que o problema está relacionado?</legend>
        <div class="choice-grid">
          <label :class="['choice-card', { 'choice-card--selected': form.category === 'birds' }]">
            <input v-model="form.category" type="radio" value="birds"> <strong>Aves</strong>
          </label>
          <label :class="['choice-card', { 'choice-card--selected': form.category === 'feed' }]">
            <input v-model="form.category" type="radio" value="feed"> <strong>Ração</strong>
          </label>
          <label :class="['choice-card', { 'choice-card--selected': form.category === 'equipment' }]">
            <input v-model="form.category" type="radio" value="equipment"> <strong>Equipamento</strong>
          </label>
          <label :class="['choice-card', { 'choice-card--selected': form.category === 'other' }]">
            <input v-model="form.category" type="radio" value="other"> <strong>Outro</strong>
          </label>
        </div>
      </fieldset>

      <div class="field">
        <label for="occurrence-description">O que está acontecendo?</label>
        <textarea id="occurrence-description" v-model.trim="form.description" required minlength="3" maxlength="5000" placeholder="Ex.: As fezes estão muito líquidas desde a manhã."></textarea>
      </div>
      <div class="field">
        <label for="occurrence-file">Foto ou áudio (opcional)</label>
        <input id="occurrence-file" type="file" accept="image/jpeg,image/png,image/webp,audio/mpeg,audio/ogg,audio/wav" :disabled="preparingFile" @change="handleFile">
        <small v-if="preparingFile" role="status">Preparando arquivo...</small>
        <small v-else-if="selectedFile && originalFileSize !== null">Arquivo: {{ formatFileSize(selectedFile.size) }}</small>
      </div>
      <button class="button" type="submit" :disabled="saving || preparingFile">{{ saving ? 'Enviando...' : 'Enviar ao técnico' }}</button>
    </form>

    <p v-if="success" class="success-message" role="status">{{ success }}</p>
    <p v-if="error" class="error-message" role="alert">{{ error }}</p>
    <p v-if="loading" role="status">Carregando...</p>
    <EmptyState v-else-if="occurrences.length === 0" title="Nenhum relato" description="Não há problemas registrados neste momento." />
    <ul v-else class="list section-gap">
      <li v-for="item in occurrences" :key="item.id" class="list-item">
        <div class="list-item__header">
          <div>
            <strong>{{ categoryLabel(item.category) }}</strong>
            <p>{{ item.farm_name }}<template v-if="item.poultry_house_name"> · {{ item.poultry_house_name }}</template><template v-if="item.flock_code"> · {{ item.flock_code }}</template></p>
          </div>
          <span class="badge">{{ statusLabel(item.status) }}</span>
        </div>
        <blockquote class="occurrence-quote">{{ item.description }}</blockquote>
        <small>Informado por {{ item.created_by_name }} em {{ new Date(item.created_at).toLocaleString('pt-BR') }}</small>

        <div v-if="canRespond" class="form-grid" style="margin-top: 1rem">
          <div class="field">
            <label :for="`reply-${item.id}`">Mensagem para o granjeiro</label>
            <textarea :id="`reply-${item.id}`" v-model="commentText[item.id]" maxlength="5000" placeholder="Peça uma informação, oriente uma ação operacional ou confirme uma visita."></textarea>
          </div>
          <div class="actions">
            <button type="button" class="button" :disabled="workingId === item.id || !commentText[item.id]?.trim()" @click="respond(item)">Enviar resposta</button>
            <button v-if="!['RESOLVED', 'CLOSED'].includes(item.status)" type="button" class="button button--secondary" :disabled="workingId === item.id" @click="changeStatus(item, 'IN_PROGRESS', 'Atendimento iniciado pelo técnico responsável.')">Assumir atendimento</button>
            <button v-if="!['RESOLVED', 'CLOSED'].includes(item.status)" type="button" class="button button--secondary" :disabled="workingId === item.id" @click="changeStatus(item, 'RESOLVED', 'Relato revisado e atendimento concluído.')">Concluir atendimento</button>
            <button v-else type="button" class="button button--secondary" :disabled="workingId === item.id" @click="changeStatus(item, 'REOPENED', 'Relato reaberto após nova informação.')">Reabrir</button>
          </div>
        </div>
      </li>
    </ul>
  </section>
</template>
