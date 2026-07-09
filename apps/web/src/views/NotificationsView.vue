<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import EmptyState from '@/components/EmptyState.vue'
import { apiRequest } from '@/services/api'
import {
  disableWebPush,
  enableWebPush,
  getPushConfiguration,
  reconcileWebPushSubscription,
  supportsWebPush,
  type PushConfiguration,
} from '@/services/push-notifications'
import type { NotificationItem } from '@/types/api'

const notifications = ref<NotificationItem[]>([])
const filter = ref<'all' | 'unread' | 'critical'>('all')
const loading = ref(true)
const error = ref<string | null>(null)
const pushConfiguration = ref<PushConfiguration>({ enabled: false, public_key: null })
const pushActive = ref(false)
const pushBusy = ref(false)
const pushMessage = ref<string | null>(null)

const visible = computed(() => notifications.value.filter((item) => {
  if (filter.value === 'unread') return item.read_at === null
  if (filter.value === 'critical') return item.severity === 'CRITICAL'
  return true
}))


async function loadPushState(): Promise<void> {
  if (!supportsWebPush()) return
  try {
    pushConfiguration.value = await getPushConfiguration()
    if (pushConfiguration.value.enabled && Notification.permission === 'granted') {
      pushActive.value = await reconcileWebPushSubscription()
    }
  } catch {
    pushConfiguration.value = { enabled: false, public_key: null }
  }
}

async function togglePush(): Promise<void> {
  pushBusy.value = true
  pushMessage.value = null
  try {
    if (pushActive.value) {
      await disableWebPush()
      pushActive.value = false
      pushMessage.value = 'Notificações deste aparelho foram desativadas.'
    } else {
      await enableWebPush(pushConfiguration.value)
      pushActive.value = true
      pushMessage.value = 'Notificações deste aparelho foram ativadas.'
    }
  } catch (caught) {
    pushMessage.value = caught instanceof Error ? caught.message : 'Não foi possível alterar as notificações.'
  } finally {
    pushBusy.value = false
  }
}

function handleLiveNotification(): void {
  void load()
}

async function load(): Promise<void> {
  loading.value = true
  error.value = null
  try {
    notifications.value = await apiRequest<NotificationItem[]>('/notifications')
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : 'Não foi possível carregar as notificações.'
  } finally {
    loading.value = false
  }
}

async function markRead(item: NotificationItem): Promise<void> {
  if (item.read_at) return
  await apiRequest<void>(`/notifications/${item.id}/read`, { method: 'POST' })
  item.read_at = new Date().toISOString()
}

async function acknowledge(item: NotificationItem): Promise<void> {
  if (item.acknowledged_at) return
  await apiRequest<void>(`/notifications/${item.id}/acknowledge`, { method: 'POST' })
  item.acknowledged_at = new Date().toISOString()
}

onMounted(() => {
  void load()
  void loadPushState()
  window.addEventListener('fieldops:notifications', handleLiveNotification)
})

onUnmounted(() => window.removeEventListener('fieldops:notifications', handleLiveNotification))
</script>

<template>
  <section>
    <header class="page-heading">
      <h1>Central de notificações</h1>
      <p>Alertas, ocorrências, pendências e informações agrupadas conforme o perfil e as preferências.</p>
    </header>
    <div v-if="supportsWebPush()" class="panel" style="margin-bottom: 1rem">
      <div class="panel__heading">
        <div>
          <h2>Notificações neste aparelho</h2>
          <p v-if="pushConfiguration.enabled">Receba alertas permitidos mesmo quando a aplicação estiver em segundo plano.</p>
          <p v-else>O provedor de Web Push não está configurado neste ambiente.</p>
        </div>
        <button
          type="button"
          class="button button--secondary"
          :disabled="pushBusy || !pushConfiguration.enabled"
          @click="togglePush"
        >
          {{ pushBusy ? 'Atualizando...' : pushActive ? 'Desativar' : 'Ativar' }}
        </button>
      </div>
      <p v-if="pushMessage" role="status">{{ pushMessage }}</p>
    </div>

    <div class="choice-grid" role="group" aria-label="Filtrar notificações" style="margin-bottom: 1rem">
      <div v-for="option in [{value:'all',label:'Todas'},{value:'unread',label:'Não lidas'},{value:'critical',label:'Críticas'}]" :key="option.value" class="choice-card">
        <input :id="`filter-${option.value}`" v-model="filter" type="radio" :value="option.value" />
        <label :for="`filter-${option.value}`">{{ option.label }}</label>
      </div>
    </div>
    <p v-if="error" class="error-message" role="alert">{{ error }}</p>
    <p v-if="loading" role="status">Carregando...</p>
    <EmptyState v-else-if="visible.length === 0" title="Nenhuma notificação" description="Não há itens para o filtro selecionado." />
    <ul v-else class="list">
      <li v-for="item in visible" :key="item.id" class="list-item" :style="item.read_at ? 'opacity:.72' : ''">
        <div class="list-item__header">
          <strong>{{ item.title }}</strong>
          <span :class="item.severity === 'CRITICAL' ? 'badge badge--critical' : 'badge'">{{ item.severity }}</span>
        </div>
        <p>{{ item.description }}</p>
        <small>{{ new Date(item.created_at).toLocaleString('pt-BR') }}</small>
        <div class="actions" style="margin-top: .7rem">
          <button v-if="!item.read_at" type="button" class="button button--secondary" @click="markRead(item)">Marcar como lida</button>
          <button v-if="item.severity === 'CRITICAL' && !item.acknowledged_at" type="button" class="button" @click="acknowledge(item)">Confirmar recebimento</button>
        </div>
      </li>
    </ul>
  </section>
</template>
