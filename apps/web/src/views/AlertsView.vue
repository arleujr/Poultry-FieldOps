<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import EmptyState from '@/components/EmptyState.vue'
import { apiRequest } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import type { AlertItem } from '@/types/api'

const auth = useAuthStore()
const alerts = ref<AlertItem[]>([])
const filter = ref<'OPEN' | 'CRITICAL' | 'ALL'>('OPEN')
const loading = ref(true)
const workingId = ref<string | null>(null)
const error = ref<string | null>(null)

const visibleAlerts = computed(() => alerts.value.filter((alert) => {
  if (filter.value === 'CRITICAL') return alert.severity === 'CRITICAL' && alert.status !== 'RESOLVED'
  if (filter.value === 'OPEN') return alert.status !== 'RESOLVED'
  return true
}))

const canAcknowledge = computed(() => auth.hasRole('ADMIN', 'MANAGER', 'TECHNICIAN'))
const canResolve = computed(() => auth.hasRole('ADMIN', 'MANAGER'))

async function load(): Promise<void> {
  loading.value = true
  error.value = null
  try {
    alerts.value = await apiRequest<AlertItem[]>('/alerts')
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : 'Não foi possível carregar os alertas.'
  } finally {
    loading.value = false
  }
}

async function act(alert: AlertItem, action: 'acknowledge' | 'resolve'): Promise<void> {
  const defaultReason = action === 'acknowledge'
    ? 'Alerta revisado e recebido pelo responsável.'
    : 'Providência registrada e alerta encerrado pelo responsável.'
  const reason = window.prompt('Informe o motivo para manter a rastreabilidade:', defaultReason)
  if (!reason || reason.trim().length < 3) return

  workingId.value = alert.id
  error.value = null
  try {
    const result = await apiRequest<{ status: string; acknowledged_at?: string; resolved_at?: string }>(
      `/alerts/${alert.id}/${action}`,
      { method: 'POST', body: JSON.stringify({ reason: reason.trim() }) },
    )
    alert.status = result.status
    if (result.acknowledged_at) alert.acknowledged_at = result.acknowledged_at
    if (result.resolved_at) alert.resolved_at = result.resolved_at
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : 'Não foi possível atualizar o alerta.'
  } finally {
    workingId.value = null
  }
}

onMounted(load)
</script>

<template>
  <section>
    <header class="page-heading">
      <h1>Alertas operacionais</h1>
      <p>Eventos avaliados pelas regras configuradas, limitados ao escopo autorizado. Alertas sanitários apoiam a decisão humana e não constituem diagnóstico.</p>
    </header>

    <div class="choice-grid" role="group" aria-label="Filtrar alertas" style="margin-bottom: 1rem">
      <div v-for="option in [{ value: 'OPEN', label: 'Abertos' }, { value: 'CRITICAL', label: 'Críticos' }, { value: 'ALL', label: 'Todos' }]" :key="option.value" class="choice-card">
        <input :id="`alert-filter-${option.value}`" v-model="filter" type="radio" :value="option.value" />
        <label :for="`alert-filter-${option.value}`">{{ option.label }}</label>
      </div>
    </div>

    <p v-if="error" class="error-message" role="alert">{{ error }}</p>
    <p v-if="loading" role="status">Carregando...</p>
    <EmptyState v-else-if="visibleAlerts.length === 0" title="Nenhum alerta" description="Não há alertas para o filtro selecionado." />
    <ul v-else class="list">
      <li v-for="alert in visibleAlerts" :key="alert.id" class="list-item">
        <div class="list-item__header">
          <strong>{{ alert.title }}</strong>
          <span :class="alert.severity === 'CRITICAL' ? 'badge badge--critical' : 'badge'">{{ alert.severity }}</span>
        </div>
        <p>{{ alert.description }}</p>
        <p><span class="badge">{{ alert.category }}</span> <span class="badge">{{ alert.status }}</span></p>
        <small>Criado em {{ new Date(alert.created_at).toLocaleString('pt-BR') }}</small>
        <div class="actions" style="margin-top: .7rem">
          <button v-if="canAcknowledge && !alert.acknowledged_at && alert.status !== 'RESOLVED'" type="button" class="button button--secondary" :disabled="workingId === alert.id" @click="act(alert, 'acknowledge')">
            Confirmar recebimento
          </button>
          <button v-if="canResolve && alert.status !== 'RESOLVED'" type="button" class="button" :disabled="workingId === alert.id" @click="act(alert, 'resolve')">
            Resolver alerta
          </button>
        </div>
      </li>
    </ul>
  </section>
</template>
