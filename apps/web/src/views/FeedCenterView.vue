<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import EmptyState from '@/components/EmptyState.vue'
import MetricCard from '@/components/MetricCard.vue'
import { apiRequest } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import type {
  FarmWorkerDashboard,
  FeedCenterDelivery,
  FeedCenterHistoryItem,
  FeedCenterRequest,
  FeedCenterResponse,
  FeedHistory,
  FeedType,
  FieldFlock,
  SiloItem,
} from '@/types/api'

const auth = useAuthStore()
const isFarmWorker = computed(() => auth.hasRole('FARM_WORKER'))
const data = ref<FeedCenterResponse | null>(null)
const workerFlocks = ref<FieldFlock[]>([])
const silos = ref<SiloItem[]>([])
const feedTypes = ref<FeedType[]>([])
const workerHistory = ref<FeedHistory | null>(null)
const loading = ref(true)
const saving = ref(false)
const error = ref<string | null>(null)
const success = ref<string | null>(null)
const filters = reactive({ farm_id: '', status: '', include_closed: false })
const workerForm = reactive({
  flock_id: '',
  mode: 'stock' as 'stock' | 'delivery',
  silo_id: '',
  feed_type_id: '',
  stock_input: 'layer' as 'layer' | 'kg',
  level_index: 1,
  quantity_kg: null as number | null,
  occurred_at: localDateTime(),
  notes: '',
})
const activeRequest = ref<{ id: string; mode: 'schedule' | 'cancel' } | null>(null)
const activeDelivery = ref<string | null>(null)
const histories = ref<Record<string, FeedCenterHistoryItem[]>>({})
const scheduleForm = reactive({ scheduled_for: localDateTime(1), quantity_kg: null as number | null, silo_id: '', source_reference: '', note: '' })
const cancelReason = ref('')
const deliveryForm = reactive({ delivered_at: localDateTime(), received_quantity_kg: null as number | null, stock_after_delivery_kg: null as number | null, measurement_method: 'ESTIMATED_KG', note: '' })

const selectedFlock = computed(() => workerFlocks.value.find((item) => item.id === workerForm.flock_id) ?? null)
const selectedSilo = computed(() => silos.value.find((item) => item.id === workerForm.silo_id) ?? null)
const latestWorkerStock = computed(() => workerHistory.value?.stocks[0] ?? null)
const attentionStocks = computed(() => data.value?.stocks.filter((item) => item.low_stock || item.stale) ?? [])

function localDateTime(offsetDays = 0): string {
  const date = new Date(Date.now() + offsetDays * 86400000)
  const local = new Date(date.getTime() - date.getTimezoneOffset() * 60000)
  return local.toISOString().slice(0, 16)
}

function decimal(value: string | number | null | undefined, suffix = ''): string {
  if (value === null || value === undefined) return 'Sem informação'
  return `${new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1 }).format(Number(value))}${suffix}`
}

function dateLabel(value: string | null | undefined, includeTime = false): string {
  if (!value) return 'Não informado'
  const date = value.length === 10 ? new Date(`${value}T12:00:00`) : new Date(value)
  return new Intl.DateTimeFormat('pt-BR', includeTime ? { dateStyle: 'short', timeStyle: 'short' } : { dateStyle: 'short' }).format(date)
}

function statusLabel(value: string): string {
  return { SUBMITTED: 'Pedido enviado', RECEIVED: 'Pedido recebido', UNDER_REVIEW: 'Em negociação', SCHEDULED: 'Entrega programada', DELIVERED: 'Entregue', CANCELLED: 'Cancelado' }[value] ?? value
}

function qualityLabel(value: string): string {
  return { ESTIMATED: 'Estimativa', CONFIRMED: 'Medição confirmada' }[value] ?? value
}

function toIso(value: string): string {
  return new Date(value).toISOString()
}

async function loadWorkerContext(): Promise<void> {
  const [dashboard, types] = await Promise.all([
    apiRequest<FarmWorkerDashboard>('/field/dashboard'),
    apiRequest<FeedType[]>('/feed/types'),
  ])
  workerFlocks.value = dashboard.flocks
  feedTypes.value = types
  if (!workerForm.flock_id && dashboard.flocks[0]) workerForm.flock_id = dashboard.flocks[0].id
}

async function loadWorkerFlock(): Promise<void> {
  if (!workerForm.flock_id || !selectedFlock.value) return
  const [siloRows, history] = await Promise.all([
    apiRequest<SiloItem[]>(`/field/silos?farm_id=${selectedFlock.value.farm_id}`),
    apiRequest<FeedHistory>(`/field/flocks/${workerForm.flock_id}/feed`),
  ])
  silos.value = siloRows
  workerHistory.value = history
  if (!siloRows.some((item) => item.id === workerForm.silo_id)) workerForm.silo_id = siloRows[0]?.id ?? ''
  if (!feedTypes.value.some((item) => item.id === workerForm.feed_type_id)) workerForm.feed_type_id = feedTypes.value[0]?.id ?? ''
  workerForm.level_index = Math.max(0, selectedSilo.value?.layer_count ?? 1)
}

async function load(): Promise<void> {
  loading.value = true
  error.value = null
  try {
    if (isFarmWorker.value) {
      await loadWorkerContext()
      await loadWorkerFlock()
    } else {
      const params = new URLSearchParams({ include_closed: String(filters.include_closed) })
      if (filters.farm_id) params.set('farm_id', filters.farm_id)
      if (filters.status) params.set('status', filters.status)
      data.value = await apiRequest<FeedCenterResponse>(`/feed-center?${params.toString()}`)
    }
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : 'Não foi possível carregar as informações de ração.'
  } finally {
    loading.value = false
  }
}

async function saveWorkerFeed(): Promise<void> {
  if (!workerForm.flock_id || !workerForm.silo_id || !workerForm.feed_type_id) return
  saving.value = true
  error.value = null
  success.value = null
  try {
    if (workerForm.mode === 'stock') {
      await apiRequest(`/field/flocks/${workerForm.flock_id}/feed/stock`, {
        method: 'POST',
        body: JSON.stringify({
          silo_id: workerForm.silo_id,
          feed_type_id: workerForm.feed_type_id,
          quantity_kg: workerForm.stock_input === 'kg' ? workerForm.quantity_kg : null,
          level_index: workerForm.stock_input === 'layer' ? workerForm.level_index : null,
          measured_at: toIso(workerForm.occurred_at),
          measurement_method: workerForm.stock_input === 'layer' ? 'VISUAL_LAYER' : 'ESTIMATED_KG',
          notes: workerForm.notes || null,
          source: 'APP',
        }),
      })
      success.value = 'Nível do silo atualizado.'
    } else {
      if (workerForm.quantity_kg === null) return
      await apiRequest(`/field/flocks/${workerForm.flock_id}/feed/deliveries`, {
        method: 'POST',
        body: JSON.stringify({
          silo_id: workerForm.silo_id,
          feed_type_id: workerForm.feed_type_id,
          quantity_kg: workerForm.quantity_kg,
          delivered_at: toIso(workerForm.occurred_at),
          source_reference: null,
          document_reference: null,
          notes: workerForm.notes || null,
        }),
      })
      success.value = 'Chegada de ração registrada.'
    }
    workerForm.notes = ''
    workerForm.quantity_kg = null
    await loadWorkerFlock()
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : 'Não foi possível salvar a informação.'
  } finally {
    saving.value = false
  }
}

async function transitionRequest(item: FeedCenterRequest, status: 'RECEIVED' | 'UNDER_REVIEW'): Promise<void> {
  saving.value = true
  error.value = null
  try {
    await apiRequest(`/feed-center/requests/${item.id}`, { method: 'PATCH', body: JSON.stringify({ status, note: status === 'RECEIVED' ? 'Pedido recebido pelo técnico.' : 'Quantidade e data em negociação com a logística.' }) })
    success.value = status === 'RECEIVED' ? 'Pedido recebido.' : 'Pedido em negociação.'
    await load()
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : 'Não foi possível atualizar o pedido.'
  } finally {
    saving.value = false
  }
}

function openSchedule(item: FeedCenterRequest): void {
  activeRequest.value = { id: item.id, mode: 'schedule' }
  scheduleForm.scheduled_for = localDateTime(1)
  scheduleForm.quantity_kg = Number(item.requested_quantity_kg)
  scheduleForm.silo_id = item.silo_id ?? ''
  scheduleForm.source_reference = ''
  scheduleForm.note = ''
}

async function scheduleRequest(item: FeedCenterRequest): Promise<void> {
  saving.value = true
  error.value = null
  try {
    await apiRequest(`/feed-center/requests/${item.id}/schedule`, { method: 'POST', body: JSON.stringify({ scheduled_for: toIso(scheduleForm.scheduled_for), quantity_kg: scheduleForm.quantity_kg, silo_id: scheduleForm.silo_id || null, source_reference: scheduleForm.source_reference || null, note: scheduleForm.note }) })
    activeRequest.value = null
    success.value = 'Entrega programada.'
    await load()
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : 'Não foi possível programar a entrega.'
  } finally {
    saving.value = false
  }
}

async function cancelRequest(item: FeedCenterRequest): Promise<void> {
  saving.value = true
  error.value = null
  try {
    await apiRequest(`/feed-center/requests/${item.id}/cancel`, { method: 'POST', body: JSON.stringify({ note: cancelReason.value }) })
    activeRequest.value = null
    success.value = 'Pedido cancelado.'
    await load()
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : 'Não foi possível cancelar o pedido.'
  } finally {
    saving.value = false
  }
}

function openDelivery(item: FeedCenterDelivery): void {
  activeDelivery.value = item.id
  deliveryForm.delivered_at = localDateTime()
  deliveryForm.received_quantity_kg = Number(item.quantity_kg)
  deliveryForm.stock_after_delivery_kg = null
  deliveryForm.note = ''
}

async function confirmDelivery(item: FeedCenterDelivery): Promise<void> {
  saving.value = true
  error.value = null
  try {
    await apiRequest(`/feed-center/deliveries/${item.id}/confirm`, { method: 'POST', body: JSON.stringify({ delivered_at: toIso(deliveryForm.delivered_at), received_quantity_kg: deliveryForm.received_quantity_kg, stock_after_delivery_kg: deliveryForm.stock_after_delivery_kg, measurement_method: deliveryForm.measurement_method, note: deliveryForm.note || null }) })
    activeDelivery.value = null
    success.value = 'Recebimento confirmado.'
    await load()
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : 'Não foi possível confirmar o recebimento.'
  } finally {
    saving.value = false
  }
}

async function toggleHistory(item: FeedCenterRequest): Promise<void> {
  if (histories.value[item.id]) {
    const copy = { ...histories.value }
    delete copy[item.id]
    histories.value = copy
    return
  }
  histories.value = { ...histories.value, [item.id]: await apiRequest<FeedCenterHistoryItem[]>(`/feed-center/requests/${item.id}/history`) }
}

watch(() => workerForm.flock_id, () => { if (isFarmWorker.value) void loadWorkerFlock() })
onMounted(load)
</script>

<template>
  <section>
    <header class="page-heading page-heading--with-action">
      <div>
        <p class="eyebrow">Ração</p>
        <h1>{{ isFarmWorker ? 'Ração do lote' : 'Acompanhamento de ração' }}</h1>
        <p v-if="isFarmWorker">Registre quando chegar ração ou atualize até qual camada do silo ela está.</p>
        <p v-else>Acompanhe os silos e registre os pedidos feitos à logística.</p>
      </div>
      <button class="button button--secondary" type="button" :disabled="loading" @click="load">Atualizar</button>
    </header>

    <p v-if="error" class="error-message" role="alert">{{ error }}</p>
    <p v-if="success" class="success-message" role="status">{{ success }}</p>
    <p v-if="loading" role="status">Carregando...</p>

    <template v-else-if="isFarmWorker">
      <article class="panel form-grid">
        <div v-if="workerFlocks.length > 1" class="field">
          <label for="worker-feed-flock">Lote</label>
          <select id="worker-feed-flock" v-model="workerForm.flock_id"><option v-for="flock in workerFlocks" :key="flock.id" :value="flock.id">{{ flock.farm_name }} · {{ flock.poultry_house_name }} · {{ flock.code }}</option></select>
        </div>

        <div v-if="selectedFlock" class="feed-worker-summary">
          <div><span>Última informação</span><strong>{{ latestWorkerStock ? decimal(latestWorkerStock.quantity_kg, ' kg') : 'Sem atualização' }}</strong></div>
          <div><span>Silo</span><strong>{{ latestWorkerStock?.silo_name ?? selectedSilo?.name ?? 'Não cadastrado' }}</strong></div>
          <div><span>Atualizado em</span><strong>{{ dateLabel(latestWorkerStock?.measured_at, true) }}</strong></div>
          <div><span>Previsão atual</span><strong>{{ selectedFlock.metrics.estimated_feed_days_remaining ? `aprox. ${decimal(selectedFlock.metrics.estimated_feed_days_remaining)} dias` : 'Dados insuficientes' }}</strong></div>
        </div>

        <fieldset class="choice-fieldset">
          <legend>O que será registrado?</legend>
          <div class="choice-grid choice-grid--two">
            <label :class="['choice-card', { 'choice-card--selected': workerForm.mode === 'stock' }]"><input v-model="workerForm.mode" type="radio" value="stock"><strong>Atualizar o silo</strong><span>Informe a camada ou um peso aproximado.</span></label>
            <label :class="['choice-card', { 'choice-card--selected': workerForm.mode === 'delivery' }]"><input v-model="workerForm.mode" type="radio" value="delivery"><strong>Registrar chegada</strong><span>Informe quanto de ração foi recebido.</span></label>
          </div>
        </fieldset>

        <form class="form-grid" @submit.prevent="saveWorkerFeed">
          <div class="form-grid form-grid--two">
            <div class="field"><label for="worker-silo">Silo</label><select id="worker-silo" v-model="workerForm.silo_id" required><option value="" disabled>Selecione</option><option v-for="silo in silos" :key="silo.id" :value="silo.id">{{ silo.name }}</option></select></div>
            <div class="field"><label for="worker-feed-type">Tipo de ração</label><select id="worker-feed-type" v-model="workerForm.feed_type_id" required><option value="" disabled>Selecione</option><option v-for="type in feedTypes" :key="type.id" :value="type.id">{{ type.name }}</option></select></div>
          </div>

          <template v-if="workerForm.mode === 'stock'">
            <fieldset class="choice-fieldset">
              <legend>Como prefere informar?</legend>
              <div class="choice-grid choice-grid--two">
                <label :class="['choice-card', { 'choice-card--selected': workerForm.stock_input === 'layer' }]"><input v-model="workerForm.stock_input" type="radio" value="layer"><strong>Camada do silo</strong></label>
                <label :class="['choice-card', { 'choice-card--selected': workerForm.stock_input === 'kg' }]"><input v-model="workerForm.stock_input" type="radio" value="kg"><strong>Peso aproximado</strong></label>
              </div>
            </fieldset>
            <div v-if="workerForm.stock_input === 'layer'" class="field">
              <label for="silo-layer">Até qual camada o silo está cheio?</label>
              <select id="silo-layer" v-model.number="workerForm.level_index" required>
                <option :value="0">Vazio</option>
                <option v-for="layer in selectedSilo?.layer_count ?? 0" :key="layer" :value="layer">Camada {{ layer }} de {{ selectedSilo?.layer_count }}</option>
              </select>
              <small>A quantidade em quilos será uma estimativa baseada na capacidade cadastrada do silo.</small>
            </div>
            <div v-else class="field"><label for="stock-kg">Quantidade aproximada (kg)</label><input id="stock-kg" v-model.number="workerForm.quantity_kg" type="number" min="0" step="1" required></div>
          </template>
          <div v-else class="field"><label for="delivery-kg">Quantidade recebida (kg)</label><input id="delivery-kg" v-model.number="workerForm.quantity_kg" type="number" min="1" step="1" required></div>

          <div class="field"><label for="feed-time">Data e horário</label><input id="feed-time" v-model="workerForm.occurred_at" type="datetime-local" required></div>
          <div class="field"><label for="feed-notes">Observação (opcional)</label><textarea id="feed-notes" v-model.trim="workerForm.notes" maxlength="1000"></textarea></div>
          <button class="button" type="submit" :disabled="saving">{{ saving ? 'Salvando...' : workerForm.mode === 'stock' ? 'Salvar nível do silo' : 'Registrar chegada' }}</button>
        </form>
      </article>
    </template>

    <template v-else-if="data">
      <article class="panel feed-filters">
        <div class="field"><label for="feed-farm">Granja</label><select id="feed-farm" v-model="filters.farm_id"><option value="">Todas</option><option v-for="farm in data.farms" :key="farm.id" :value="farm.id">{{ farm.name }}</option></select></div>
        <div class="field"><label for="feed-status">Situação do pedido</label><select id="feed-status" v-model="filters.status"><option value="">Em aberto</option><option value="SUBMITTED">Enviado</option><option value="RECEIVED">Recebido</option><option value="UNDER_REVIEW">Em negociação</option><option value="SCHEDULED">Programado</option><option value="DELIVERED">Entregue</option><option value="CANCELLED">Cancelado</option></select></div>
        <label class="checkbox-field"><input v-model="filters.include_closed" type="checkbox"> Mostrar concluídos</label>
        <button class="button" type="button" @click="load">Aplicar</button>
      </article>

      <div class="metrics-grid metrics-grid--operations section-gap">
        <MetricCard label="Pedidos em aberto" :value="data.summary.open_requests" />
        <MetricCard label="Pedidos com data vencida" :value="data.summary.overdue_requests" :critical="data.summary.overdue_requests > 0" />
        <MetricCard label="Entregas programadas" :value="data.summary.scheduled_deliveries" />
        <MetricCard label="Silos abaixo do limite" :value="data.summary.low_stock" :critical="data.summary.low_stock > 0" />
        <MetricCard label="Silos sem atualização recente" :value="data.summary.stale_stock" />
      </div>

      <article class="panel section-gap">
        <div class="panel__heading"><div><p class="eyebrow">Silos</p><h2>Posições que precisam de atenção</h2></div></div>
        <div v-if="attentionStocks.length" class="grid grid--two">
          <article v-for="stock in attentionStocks" :key="stock.silo_id" class="list-item">
            <div class="list-item__header"><strong>{{ stock.farm_name }}</strong><span :class="['badge', { 'badge--critical': stock.low_stock }]">{{ stock.low_stock ? 'Estoque baixo' : 'Atualização antiga' }}</span></div>
            <p>{{ stock.silo_name }} · {{ stock.feed_type }}</p>
            <strong>{{ decimal(stock.quantity_kg, ' kg') }}</strong>
            <p v-if="stock.stock_percentage !== null">{{ stock.stock_percentage }}% da capacidade cadastrada</p>
            <small>{{ qualityLabel(stock.data_quality) }} · {{ dateLabel(stock.measured_at, true) }}</small>
            <RouterLink v-if="stock.flock_id" class="text-link" :to="`/flocks/${stock.flock_id}?tab=feed`">Abrir lote</RouterLink>
          </article>
        </div>
        <EmptyState v-else title="Nenhum silo em atenção" description="Não há posição abaixo do limite ou desatualizada nos filtros atuais." />
      </article>

      <article class="panel section-gap">
        <div class="panel__heading"><div><p class="eyebrow">Pedidos feitos pelo técnico</p><h2>Solicitações à logística</h2></div></div>
        <div v-if="data.requests.length" class="feed-request-list">
          <article v-for="item in data.requests" :key="item.id" class="feed-request-card" :class="{ 'feed-request-card--overdue': item.overdue }">
            <div class="feed-request-card__header"><div><span class="badge">{{ statusLabel(item.status) }}</span><h3>{{ item.farm_name }}</h3><p>{{ item.poultry_house_name }} · {{ item.flock_code }} · {{ item.feed_type }}</p></div><div class="feed-request-card__quantity"><span>Quantidade</span><strong>{{ decimal(item.requested_quantity_kg, ' kg') }}</strong></div></div>
            <dl class="feed-request-card__details"><div><dt>Estoque usado no pedido</dt><dd>{{ decimal(item.current_stock_kg, ' kg') }}</dd></div><div><dt>Data necessária</dt><dd>{{ dateLabel(item.desired_delivery_date) }}</dd></div><div><dt>Solicitado por</dt><dd>{{ item.requested_by_name ?? 'Técnico' }}</dd></div><div v-if="item.scheduled_for"><dt>Entrega programada</dt><dd>{{ dateLabel(item.scheduled_for, true) }}</dd></div></dl>
            <p v-if="item.reason">{{ item.reason }}</p>
            <div class="actions">
              <button v-if="item.status === 'SUBMITTED' && item.can_review" class="button button--secondary button--small" type="button" @click="transitionRequest(item, 'RECEIVED')">Registrar recebimento</button>
              <button v-if="['SUBMITTED', 'RECEIVED'].includes(item.status) && item.can_review" class="button button--secondary button--small" type="button" @click="transitionRequest(item, 'UNDER_REVIEW')">Registrar negociação</button>
              <button v-if="item.can_schedule" class="button button--small" type="button" @click="openSchedule(item)">Programar entrega</button>
              <button v-if="item.can_cancel" class="text-button text-button--danger" type="button" @click="activeRequest = { id: item.id, mode: 'cancel' }; cancelReason = ''">Cancelar</button>
              <button class="text-button" type="button" @click="toggleHistory(item)">{{ histories[item.id] ? 'Ocultar histórico' : 'Ver histórico' }}</button>
              <RouterLink class="text-link" :to="`/flocks/${item.flock_id}?tab=feed`">Abrir lote</RouterLink>
            </div>
            <form v-if="activeRequest?.id === item.id && activeRequest.mode === 'schedule'" class="feed-action-form" @submit.prevent="scheduleRequest(item)">
              <h4>Programar entrega</h4>
              <div class="form-grid form-grid--two"><div class="field"><label :for="`schedule-at-${item.id}`">Data e horário</label><input :id="`schedule-at-${item.id}`" v-model="scheduleForm.scheduled_for" type="datetime-local" required></div><div class="field"><label :for="`schedule-quantity-${item.id}`">Quantidade (kg)</label><input :id="`schedule-quantity-${item.id}`" v-model.number="scheduleForm.quantity_kg" type="number" min="1" required></div><div class="field"><label :for="`schedule-ref-${item.id}`">Referência da logística</label><input :id="`schedule-ref-${item.id}`" v-model.trim="scheduleForm.source_reference"></div><div class="field"><label :for="`schedule-note-${item.id}`">Observação</label><textarea :id="`schedule-note-${item.id}`" v-model.trim="scheduleForm.note" required></textarea></div></div>
              <div class="actions"><button class="button" :disabled="saving">Confirmar</button><button class="button button--secondary" type="button" @click="activeRequest = null">Voltar</button></div>
            </form>
            <form v-if="activeRequest?.id === item.id && activeRequest.mode === 'cancel'" class="feed-action-form" @submit.prevent="cancelRequest(item)"><div class="field"><label :for="`cancel-${item.id}`">Motivo</label><textarea :id="`cancel-${item.id}`" v-model.trim="cancelReason" required></textarea></div><div class="actions"><button class="button button--danger" :disabled="saving">Confirmar cancelamento</button><button class="button button--secondary" type="button" @click="activeRequest = null">Voltar</button></div></form>
            <ol v-if="histories[item.id]" class="feed-history"><li v-for="history in histories[item.id]" :key="history.id"><strong>{{ statusLabel(history.new_status) }}</strong><span>{{ dateLabel(history.created_at, true) }} · {{ history.changed_by_name }}</span><p v-if="history.note">{{ history.note }}</p></li></ol>
          </article>
        </div>
        <EmptyState v-else title="Nenhum pedido" description="Não há solicitações compatíveis com os filtros." />
      </article>

      <article class="panel section-gap">
        <div class="panel__heading"><div><p class="eyebrow">Entregas</p><h2>Programações aguardando recebimento</h2></div></div>
        <div v-if="data.deliveries.length" class="feed-delivery-list">
          <article v-for="item in data.deliveries" :key="item.id" class="feed-delivery-card">
            <div class="list-item__header"><div><strong>{{ item.farm_name }}</strong><p>{{ item.poultry_house_name }} · {{ item.feed_type }}</p></div><span class="badge">{{ statusLabel(item.status) }}</span></div>
            <p><strong>{{ decimal(item.quantity_kg, ' kg') }}</strong> · {{ dateLabel(item.scheduled_for, true) }}</p>
            <div class="actions"><button v-if="item.can_confirm" class="button button--small" type="button" @click="openDelivery(item)">Confirmar recebimento</button><RouterLink v-if="item.flock_id" class="text-link" :to="`/flocks/${item.flock_id}?tab=feed`">Abrir lote</RouterLink></div>
            <form v-if="activeDelivery === item.id" class="feed-action-form" @submit.prevent="confirmDelivery(item)"><div class="form-grid form-grid--two"><div class="field"><label :for="`delivery-at-${item.id}`">Recebido em</label><input :id="`delivery-at-${item.id}`" v-model="deliveryForm.delivered_at" type="datetime-local" required></div><div class="field"><label :for="`delivery-qty-${item.id}`">Quantidade recebida</label><input :id="`delivery-qty-${item.id}`" v-model.number="deliveryForm.received_quantity_kg" type="number" min="1" required></div><div class="field"><label :for="`delivery-stock-${item.id}`">Estoque após a entrega (opcional)</label><input :id="`delivery-stock-${item.id}`" v-model.number="deliveryForm.stock_after_delivery_kg" type="number" min="0"></div><div class="field"><label :for="`delivery-note-${item.id}`">Observação</label><textarea :id="`delivery-note-${item.id}`" v-model.trim="deliveryForm.note"></textarea></div></div><div class="actions"><button class="button" :disabled="saving">Confirmar</button><button class="button button--secondary" type="button" @click="activeDelivery = null">Voltar</button></div></form>
          </article>
        </div>
        <EmptyState v-else title="Sem entregas programadas" description="Nenhuma entrega está aguardando confirmação." />
      </article>
    </template>
  </section>
</template>
