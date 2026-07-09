<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import EmptyState from '@/components/EmptyState.vue'
import MetricCard from '@/components/MetricCard.vue'
import { apiRequest } from '@/services/api'
import type { AgendaHistoryItem, AgendaItem, AgendaResponse } from '@/types/api'

const today = new Date()

function dateInput(offsetDays: number): string {
  const value = new Date(today)
  value.setDate(value.getDate() + offsetDays)
  return value.toISOString().slice(0, 10)
}

const filters = reactive({
  start_date: dateInput(-7),
  end_date: dateInput(14),
  status: '',
  activity_type: '',
  include_completed: false,
})
const agenda = ref<AgendaResponse | null>(null)
const loading = ref(true)
const saving = ref(false)
const error = ref<string | null>(null)
const success = ref<string | null>(null)
const activeAction = ref<{ id: string; mode: 'complete' | 'reschedule' | 'cancel' } | null>(null)
const actionForm = reactive({ due_at: '', reason: '', completion_notes: '', priority: 'NORMAL' })
const histories = ref<Record<string, AgendaHistoryItem[]>>({})
const historyLoading = ref<string | null>(null)

const groupedItems = computed(() => {
  const groups = new Map<string, AgendaItem[]>()
  for (const item of agenda.value?.items ?? []) {
    const key = item.due_local.slice(0, 10)
    const existing = groups.get(key) ?? []
    existing.push(item)
    groups.set(key, existing)
  }
  return Array.from(groups.entries()).map(([date, items]) => ({ date, items }))
})

function dateLabel(value: string, includeTime = false): string {
  const date = new Date(value)
  return new Intl.DateTimeFormat('pt-BR', includeTime
    ? { dateStyle: 'medium', timeStyle: 'short' }
    : { dateStyle: 'full' }).format(date)
}

function dueLabel(item: AgendaItem): string {
  if (item.all_day) return new Date(item.due_local).toLocaleDateString('pt-BR')
  return dateLabel(item.due_local, true)
}

function executorLabel(item: AgendaItem): string {
  return item.execution_role === 'FARM_WORKER' ? 'Granjeiro' : 'Técnico'
}

function typeLabel(value: string): string {
  return {
    WEIGHING: 'Pesagem',
    NECROPSY: 'Necropsia',
    SWAB: 'Coleta de swab',
    FOLLOW_UP: 'Retorno técnico',
    VISIT: 'Visita',
    FEED_CHECK: 'Conferência de ração',
    INTER_FLOCK: 'Vazio sanitário',
  }[value] ?? value.replace(/_/g, ' ').toLocaleLowerCase('pt-BR')
}

function statusLabel(value: AgendaItem['status']): string {
  return {
    PENDING: 'Pendente',
    IN_PROGRESS: 'Em andamento',
    COMPLETED: 'Concluída',
    CANCELLED: 'Cancelada',
  }[value]
}

function priorityLabel(value: AgendaItem['priority']): string {
  return { LOW: 'Baixa', NORMAL: 'Normal', HIGH: 'Alta', URGENT: 'Urgente' }[value]
}

function historyItems(id: string): AgendaHistoryItem[] {
  return histories.value[id] ?? []
}

async function load(): Promise<void> {
  loading.value = true
  error.value = null
  try {
    const params = new URLSearchParams({
      start_date: filters.start_date,
      end_date: filters.end_date,
      include_completed: String(filters.include_completed),
    })
    if (filters.status) params.set('status', filters.status)
    if (filters.activity_type) params.set('activity_type', filters.activity_type)
    agenda.value = await apiRequest<AgendaResponse>(`/agenda?${params.toString()}`)
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : 'Não foi possível carregar a agenda.'
  } finally {
    loading.value = false
  }
}

function openAction(item: AgendaItem, mode: 'complete' | 'reschedule' | 'cancel'): void {
  activeAction.value = { id: item.id, mode }
  actionForm.due_at = item.due_local.slice(0, 16)
  actionForm.reason = ''
  actionForm.completion_notes = ''
  actionForm.priority = item.priority
  success.value = null
}

function closeAction(): void {
  activeAction.value = null
}

async function startActivity(item: AgendaItem): Promise<void> {
  await updateActivity(item.id, {
    status: 'IN_PROGRESS',
    reason: 'Atividade iniciada pela agenda operacional.',
  }, 'Atividade iniciada.')
}

async function submitAction(item: AgendaItem): Promise<void> {
  if (!activeAction.value) return
  if (activeAction.value.mode === 'complete') {
    await updateActivity(item.id, {
      status: 'COMPLETED',
      reason: actionForm.reason,
      completion_notes: actionForm.completion_notes,
    }, 'Atividade concluída.')
  } else if (activeAction.value.mode === 'reschedule') {
    await updateActivity(item.id, {
      due_at: new Date(actionForm.due_at).toISOString(),
      priority: actionForm.priority,
      reason: actionForm.reason,
    }, 'Atividade reprogramada.')
  } else {
    await updateActivity(item.id, {
      status: 'CANCELLED',
      reason: actionForm.reason,
    }, 'Atividade cancelada.')
  }
}

async function updateActivity(id: string, payload: Record<string, unknown>, message: string): Promise<void> {
  saving.value = true
  error.value = null
  try {
    await apiRequest(`/agenda/activities/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    })
    success.value = message
    activeAction.value = null
    delete histories.value[id]
    await load()
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : 'Não foi possível atualizar a atividade.'
  } finally {
    saving.value = false
  }
}

async function toggleHistory(item: AgendaItem): Promise<void> {
  if (histories.value[item.id]) {
    const copy = { ...histories.value }
    delete copy[item.id]
    histories.value = copy
    return
  }
  historyLoading.value = item.id
  try {
    histories.value = {
      ...histories.value,
      [item.id]: await apiRequest<AgendaHistoryItem[]>(`/agenda/activities/${item.id}/history`),
    }
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : 'Não foi possível carregar o histórico.'
  } finally {
    historyLoading.value = null
  }
}

onMounted(load)
</script>

<template>
  <section>
    <header class="page-heading">
      <p class="eyebrow">Rotina de campo</p>
      <h1>Agenda operacional</h1>
      <p>Atividades organizadas por prazo, prioridade, granja e responsável.</p>
    </header>

    <article class="panel agenda-filters">
      <div class="field"><label for="agenda-start">De</label><input id="agenda-start" v-model="filters.start_date" type="date" /></div>
      <div class="field"><label for="agenda-end">Até</label><input id="agenda-end" v-model="filters.end_date" type="date" /></div>
      <div class="field"><label for="agenda-status">Status</label><select id="agenda-status" v-model="filters.status"><option value="">Todos em aberto</option><option value="PENDING">Pendente</option><option value="IN_PROGRESS">Em andamento</option><option value="COMPLETED">Concluída</option><option value="CANCELLED">Cancelada</option></select></div>
      <div class="field"><label for="agenda-type">Tipo</label><select id="agenda-type" v-model="filters.activity_type"><option value="">Todos</option><option value="WEIGHING">Pesagem</option><option value="NECROPSY">Necropsia</option><option value="SWAB">Coleta de swab</option><option value="FOLLOW_UP">Retorno técnico</option><option value="VISIT">Visita</option></select></div>
      <label class="checkbox-field"><input v-model="filters.include_completed" type="checkbox" /> Incluir concluídas</label>
      <button class="button" type="button" @click="load">Aplicar filtros</button>
    </article>

    <p v-if="success" class="success-message" role="status">{{ success }}</p>
    <article v-if="error" class="panel"><p class="error-message" role="alert">{{ error }}</p></article>
    <p v-if="loading" role="status">Carregando agenda...</p>

    <template v-else-if="agenda">
      <div class="metrics-grid agenda-summary">
        <MetricCard label="Atividades no período" :value="agenda.summary.total" />
        <MetricCard label="Vencidas" :value="agenda.summary.overdue" :critical="agenda.summary.overdue > 0" />
        <MetricCard label="Para hoje" :value="agenda.summary.due_today" />
        <MetricCard label="Urgentes" :value="agenda.summary.urgent" :critical="agenda.summary.urgent > 0" />
        <MetricCard v-if="filters.include_completed" label="Concluídas" :value="agenda.summary.completed" />
      </div>

      <div v-if="groupedItems.length" class="agenda-groups section-gap">
        <section v-for="group in groupedItems" :key="group.date" class="agenda-day">
          <div class="section-heading"><div><p class="eyebrow">{{ group.items.length }} atividade(s)</p><h2>{{ dateLabel(`${group.date}T12:00:00`) }}</h2></div></div>
          <div class="agenda-list">
            <article v-for="item in group.items" :key="item.id" class="panel agenda-item" :class="{ 'agenda-item--overdue': item.overdue, 'agenda-item--completed': item.status === 'COMPLETED' }">
              <div class="agenda-item__header">
                <div>
                  <div class="agenda-item__badges"><span class="badge" :class="{ 'badge--critical': item.priority === 'URGENT' || item.overdue }">{{ priorityLabel(item.priority) }}</span><span class="badge">{{ typeLabel(item.activity_type) }}</span><span class="badge">{{ statusLabel(item.status) }}</span></div>
                  <h3>{{ item.title }}</h3>
                  <p>{{ item.farm_name }}<template v-if="item.poultry_house_name"> · {{ item.poultry_house_name }}</template><template v-if="item.flock_code"> · {{ item.flock_code }}</template></p>
                </div>
                <time :datetime="item.due_at"><strong>{{ dueLabel(item) }}</strong><span v-if="item.overdue" class="overdue-label">Prazo vencido</span></time>
              </div>
              <p v-if="item.description">{{ item.description }}</p>
              <dl class="agenda-item__meta"><div><dt>Executado por</dt><dd>{{ executorLabel(item) }}</dd></div><div><dt>Responsável</dt><dd>{{ item.assigned_to_name ?? 'Ainda não atribuído' }}</dd></div></dl><p v-if="item.execution_role === 'FARM_WORKER' && !item.can_complete && !['COMPLETED', 'CANCELLED'].includes(item.status)" class="muted">Aguardando registro do granjeiro.</p>

              <div class="actions agenda-item__actions">
                <RouterLink v-if="item.flock_id" class="button button--secondary button--small" :to="`/flocks/${item.flock_id}`">Abrir lote</RouterLink>
                <button v-if="item.can_complete && item.status === 'PENDING'" class="button button--secondary button--small" type="button" @click="startActivity(item)">Iniciar minha atividade</button>
                <button v-if="item.can_complete && ['PENDING', 'IN_PROGRESS'].includes(item.status)" class="button button--small" type="button" @click="openAction(item, 'complete')">Registrar conclusão</button>
                <button v-if="item.can_manage && !['COMPLETED', 'CANCELLED'].includes(item.status)" class="button button--secondary button--small" type="button" @click="openAction(item, 'reschedule')">Reprogramar</button>
                <button v-if="item.can_manage && !['COMPLETED', 'CANCELLED'].includes(item.status)" class="text-button text-button--danger" type="button" @click="openAction(item, 'cancel')">Cancelar</button>
                <button class="text-button" type="button" @click="toggleHistory(item)">{{ histories[item.id] ? 'Ocultar histórico' : 'Ver histórico' }}</button>
              </div>

              <form v-if="activeAction?.id === item.id" class="agenda-action-form" @submit.prevent="submitAction(item)">
                <template v-if="activeAction.mode === 'reschedule'">
                  <div class="field"><label :for="`due-${item.id}`">Novo prazo</label><input :id="`due-${item.id}`" v-model="actionForm.due_at" type="datetime-local" required /></div>
                  <div class="field"><label :for="`priority-${item.id}`">Prioridade</label><select :id="`priority-${item.id}`" v-model="actionForm.priority"><option value="LOW">Baixa</option><option value="NORMAL">Normal</option><option value="HIGH">Alta</option><option value="URGENT">Urgente</option></select></div>
                </template>
                <div class="field"><label :for="`reason-${item.id}`">{{ activeAction.mode === 'complete' ? 'Motivo da conclusão' : 'Motivo da alteração' }}</label><textarea :id="`reason-${item.id}`" v-model.trim="actionForm.reason" required /></div>
                <div v-if="activeAction.mode === 'complete'" class="field"><label :for="`notes-${item.id}`">O que foi realizado</label><textarea :id="`notes-${item.id}`" v-model.trim="actionForm.completion_notes" required /></div>
                <div class="actions"><button class="button" :class="{ 'button--danger': activeAction.mode === 'cancel' }" :disabled="saving">Confirmar</button><button class="button button--secondary" type="button" @click="closeAction">Voltar</button></div>
              </form>

              <div v-if="historyLoading === item.id" class="muted" role="status">Carregando histórico...</div>
              <ol v-else-if="histories[item.id]" class="activity-history">
                <li v-for="entry in historyItems(item.id)" :key="entry.id"><strong>{{ entry.changed_by_name ?? 'Usuário' }}</strong> alterou de {{ entry.previous_status ?? 'novo' }} para {{ entry.new_status }} em {{ dateLabel(entry.created_at, true) }}.<span>{{ entry.reason }}</span></li>
                <li v-if="historyItems(item.id).length === 0">Nenhuma alteração registrada.</li>
              </ol>
            </article>
          </div>
        </section>
      </div>
      <EmptyState v-else title="Agenda sem atividades" description="Nenhuma atividade corresponde aos filtros selecionados." />
    </template>
  </section>
</template>
