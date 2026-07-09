<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import EmptyState from '@/components/EmptyState.vue'
import MetricCard from '@/components/MetricCard.vue'
import { apiRequest } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import type {
  FeedHistory,
  FeedType,
  FieldFlock,
  NecropsyRecord,
  ScheduledActivity,
  SiloItem,
  SwabRecord,
  TechnicalDiaryEntry,
  TimelineEvent,
  WeightEntry,
} from '@/types/api'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const flockId = computed(() => String(route.params.id))
const tabs = ['overview', 'timeline', 'weights', 'feed', 'routine'] as const
type Tab = (typeof tabs)[number]
const activeTab = ref<Tab>(tabs.includes(route.query.tab as Tab) ? (route.query.tab as Tab) : 'overview')
const activeForm = ref<string | null>(null)
const flock = ref<FieldFlock | null>(null)
const timeline = ref<TimelineEvent[]>([])
const weights = ref<WeightEntry[]>([])
const feed = ref<FeedHistory | null>(null)
const activities = ref<ScheduledActivity[]>([])
const diary = ref<TechnicalDiaryEntry[]>([])
const necropsies = ref<NecropsyRecord[]>([])
const swabs = ref<SwabRecord[]>([])
const silos = ref<SiloItem[]>([])
const feedTypes = ref<FeedType[]>([])
const loading = ref(true)
const saving = ref(false)
const error = ref<string | null>(null)
const success = ref<string | null>(null)

const requestForm = reactive({ silo_id: '', feed_type_id: '', requested_quantity_kg: null as number | null, current_stock_kg: null as number | null, desired_delivery_date: new Date(Date.now() + 86400000).toISOString().slice(0, 10), urgency: 'NORMAL', reason: '' })
const diaryForm = reactive({ entry_type: 'OBSERVATION', description: '', findings: '', actions_taken: '', next_follow_up_at: '', visibility: 'TEAM' })
const activityForm = reactive({ activity_type: 'FOLLOW_UP', title: '', description: '', due_at: localDateTime(1), priority: 'NORMAL' })
const necropsyForm = reactive({ occurred_at: localDateTime(), reason: 'SCHEDULED', birds_evaluated: 3, category: '', finding: '', severity: 'MODERATE', technical_conclusion: '', samples_collected: '', recommended_follow_up: '', next_review_at: '' })
const swabForm = reactive({ scheduled_for: localDateTime(1), collection_type: 'SWAB', sample_count: null as number | null, laboratory: '', protocol_reference: '', notes: '' })
const closeoutForm = reactive({ closed_on: new Date().toISOString().slice(0, 10), expected_next_placement: '', notes: '' })

const canManageTechnical = computed(() => auth.hasRole('ADMIN', 'MANAGER', 'TECHNICIAN'))
const feedStock = computed(() => feed.value?.stocks[0] ?? null)

function localDateTime(addDays = 0): string {
  const value = new Date(Date.now() + addDays * 86400000)
  value.setMinutes(value.getMinutes() - value.getTimezoneOffset())
  return value.toISOString().slice(0, 16)
}

function asIso(value: string): string {
  return new Date(value).toISOString()
}

function number(value: number): string {
  return new Intl.NumberFormat('pt-BR').format(value)
}

function decimal(value: string | null | undefined, suffix = ''): string {
  if (value === null || value === undefined) return 'Sem dado'
  return `${new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 2 }).format(Number(value))}${suffix}`
}

function dateLabel(value: string | null | undefined, withTime = false): string {
  if (!value) return 'Não informado'
  const date = value.includes('T') ? new Date(value) : new Date(`${value}T12:00:00`)
  return withTime ? date.toLocaleString('pt-BR') : date.toLocaleDateString('pt-BR')
}

function sexLabel(value: FieldFlock['sex']): string {
  return { MALE: 'Macho', FEMALE: 'Fêmea', MIXED: 'Misto' }[value]
}

function activityStatus(value: string | undefined): string {
  return { PENDING: 'Pendente', IN_PROGRESS: 'Em andamento', COMPLETED: 'Concluída', CANCELLED: 'Cancelada' }[value ?? ''] ?? value ?? 'Pendente'
}

function tabLabel(tab: Tab): string {
  return { overview: 'Visão geral', timeline: 'Linha do tempo', weights: 'Pesagens', feed: 'Ração', routine: 'Rotina técnica' }[tab]
}

async function load(): Promise<void> {
  loading.value = true
  error.value = null
  try {
    const [detail, timeRows, weightRows, feedRows, activityRows, diaryRows, necropsyRows, swabRows, typeRows] = await Promise.all([
      apiRequest<FieldFlock>(`/field/flocks/${flockId.value}`),
      apiRequest<TimelineEvent[]>(`/field/flocks/${flockId.value}/timeline`),
      apiRequest<WeightEntry[]>(`/field/flocks/${flockId.value}/weights`),
      apiRequest<FeedHistory>(`/field/flocks/${flockId.value}/feed`),
      apiRequest<ScheduledActivity[]>(`/field/flocks/${flockId.value}/activities`),
      apiRequest<TechnicalDiaryEntry[]>(`/field/flocks/${flockId.value}/diary`),
      apiRequest<NecropsyRecord[]>(`/field/flocks/${flockId.value}/necropsies`),
      apiRequest<SwabRecord[]>(`/field/flocks/${flockId.value}/swabs`),
      apiRequest<FeedType[]>('/feed/types'),
    ])
    flock.value = detail
    timeline.value = timeRows
    weights.value = weightRows
    feed.value = feedRows
    activities.value = activityRows
    diary.value = diaryRows
    necropsies.value = necropsyRows
    swabs.value = swabRows
    feedTypes.value = typeRows
    silos.value = await apiRequest<SiloItem[]>(`/field/silos?farm_id=${detail.farm_id}`)
    const defaultSilo = silos.value[0]?.id ?? ''
    const defaultType = feedTypes.value[0]?.id ?? ''
    if (!requestForm.silo_id) requestForm.silo_id = defaultSilo
    if (!requestForm.feed_type_id) requestForm.feed_type_id = defaultType
    if (feedStock.value) {
      requestForm.current_stock_kg = Number(feedStock.value.quantity_kg)
    }
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : 'Não foi possível carregar o lote.'
  } finally {
    loading.value = false
  }
}

async function perform(message: string, action: () => Promise<unknown>): Promise<void> {
  saving.value = true
  error.value = null
  success.value = null
  try {
    await action()
    success.value = message
    activeForm.value = null
    await load()
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : 'Não foi possível concluir a operação.'
  } finally {
    saving.value = false
  }
}



async function saveRequest(): Promise<void> {
  if (requestForm.requested_quantity_kg === null) return
  await perform('Solicitação de ração enviada.', () => apiRequest(`/field/flocks/${flockId.value}/feed/requests`, { method: 'POST', body: JSON.stringify({ ...requestForm, silo_id: requestForm.silo_id || null, reason: requestForm.reason || null }) }))
}

async function saveDiary(): Promise<void> {
  await perform('Entrada adicionada ao diário técnico.', () => apiRequest(`/field/flocks/${flockId.value}/diary`, { method: 'POST', body: JSON.stringify({ ...diaryForm, findings: diaryForm.findings || null, actions_taken: diaryForm.actions_taken || null, next_follow_up_at: diaryForm.next_follow_up_at ? asIso(diaryForm.next_follow_up_at) : null }) }))
}

async function saveActivity(): Promise<void> {
  await perform('Atividade adicionada ao cronograma.', () => apiRequest(`/field/flocks/${flockId.value}/activities`, { method: 'POST', body: JSON.stringify({ ...activityForm, description: activityForm.description || null, due_at: asIso(activityForm.due_at) }) }))
}

async function completeActivity(activity: ScheduledActivity): Promise<void> {
  await perform('Atividade concluída.', () => apiRequest(`/field/activities/${activity.id}/complete`, { method: 'POST', body: JSON.stringify({ completion_notes: 'Concluída pela interface operacional.' }) }))
}

async function saveNecropsy(): Promise<void> {
  const findings = necropsyForm.category && necropsyForm.finding ? [{ category: necropsyForm.category, description: necropsyForm.finding, severity: necropsyForm.severity }] : []
  await perform('Necropsia registrada no histórico do lote.', () => apiRequest(`/field/flocks/${flockId.value}/necropsies`, { method: 'POST', body: JSON.stringify({ occurred_at: asIso(necropsyForm.occurred_at), reason: necropsyForm.reason, birds_evaluated: necropsyForm.birds_evaluated, findings, technical_conclusion: necropsyForm.technical_conclusion || null, samples_collected: necropsyForm.samples_collected || null, recommended_follow_up: necropsyForm.recommended_follow_up || null, next_review_at: necropsyForm.next_review_at ? asIso(necropsyForm.next_review_at) : null }) }))
}

async function saveSwab(): Promise<void> {
  await perform('Coleta adicionada ao cronograma.', () => apiRequest(`/field/flocks/${flockId.value}/swabs`, { method: 'POST', body: JSON.stringify({ ...swabForm, scheduled_for: asIso(swabForm.scheduled_for), laboratory: swabForm.laboratory || null, protocol_reference: swabForm.protocol_reference || null, notes: swabForm.notes || null }) }))
}

async function completeSwab(swab: SwabRecord): Promise<void> {
  await perform('Coleta marcada como concluída.', () => apiRequest(`/field/swabs/${swab.id}/complete`, { method: 'POST', body: JSON.stringify({ collected_at: new Date().toISOString(), sample_count: swab.sample_count, laboratory: swab.laboratory, result_reference: null, notes: swab.notes }) }))
}

async function closeFlock(): Promise<void> {
  if (!window.confirm('Confirmar o fechamento do lote? O aviário entrará no período entre lotes.')) return
  await perform('Lote encerrado e checklist do vazio sanitário criado.', () => apiRequest(`/field/flocks/${flockId.value}/closeout`, { method: 'POST', body: JSON.stringify({ ...closeoutForm, expected_next_placement: closeoutForm.expected_next_placement || null, notes: closeoutForm.notes || null }) }))
  await router.push('/farms')
}

watch(activeTab, (tab) => {
  void router.replace({ query: { ...route.query, tab } })
})
onMounted(load)
</script>

<template>
  <section>
    <p v-if="loading" role="status">Carregando o lote...</p>
    <article v-else-if="error && !flock" class="panel"><p class="error-message">{{ error }}</p><button class="button button--secondary" @click="load">Tentar novamente</button></article>

    <template v-else-if="flock">
      <header class="flock-heading">
        <div>
          <RouterLink to="/farms" class="back-link">← Granjas e lotes</RouterLink>
          <p class="eyebrow">{{ flock.farm_name }} · {{ flock.poultry_house_name }}</p>
          <h1>{{ flock.code }}</h1>
          <p>{{ flock.genetic_line ?? 'Linhagem não informada' }} · {{ sexLabel(flock.sex) }} · alojado em {{ dateLabel(flock.placed_at) }}</p>
        </div>
        <div class="flock-heading__status"><span class="age-pill">{{ flock.metrics.bird_age_days }} dias</span><span class="badge">{{ flock.status }}</span></div>
      </header>

      <p v-if="error" class="error-message" role="alert">{{ error }}</p>
      <p v-if="success" class="success-message" role="status">{{ success }}</p>

      <nav class="tab-list" aria-label="Seções do lote">
        <button v-for="tab in tabs" :key="tab" type="button" :class="['tab-button', { 'tab-button--active': activeTab === tab }]" @click="activeTab = tab">{{ tabLabel(tab) }}</button>
      </nav>

      <template v-if="activeTab === 'overview'">
        <div class="metrics-grid metrics-grid--operations">
          <MetricCard label="Aves vivas estimadas" :value="number(flock.metrics.estimated_live_birds)" :detail="`${number(flock.initial_bird_count)} alojadas`" />
          <MetricCard label="Mortalidade acumulada" :value="flock.metrics.cumulative_mortality" :detail="flock.metrics.mortality_percentage ? `${decimal(flock.metrics.mortality_percentage, '%')} das aves alojadas` : 'Sem percentual calculado'" />
          <MetricCard label="Refugagem acumulada" :value="flock.metrics.cumulative_culls" />
          <MetricCard label="Último peso" :value="decimal(flock.metrics.latest_weight_g, ' g')" :detail="dateLabel(flock.metrics.latest_weight_date)" />
          <MetricCard label="Ganho diário desde o alojamento" :value="decimal(flock.metrics.accumulated_gpd_g_day, ' g/dia')" />
          <MetricCard label="Ganho diário entre pesagens" :value="decimal(flock.metrics.interval_gpd_g_day, ' g/dia')" />
          <MetricCard label="Estoque de ração" :value="decimal(flock.metrics.feed_stock_kg, ' kg')" :detail="flock.metrics.feed_stock_data_quality === 'ESTIMATED' ? 'Estimativa informada' : flock.metrics.feed_stock_data_quality === 'CONFIRMED' ? 'Medição confirmada' : 'Sem classificação'" />
          <MetricCard label="Conversão alimentar estimada" :value="flock.metrics.apparent_feed_conversion ?? 'Sem dados suficientes'" detail="Estimativa baseada nas entregas, estoque e último peso." />
        </div>

        <div class="grid grid--two section-gap">
          <article class="panel">
            <div class="panel__heading"><h2>Identificação e origem do lote</h2><p>Dados do alojamento e rastreabilidade das aves.</p></div>
            <dl class="detail-list">
              <div><dt>Produção</dt><dd>Frango de corte</dd></div>
              <div><dt>Linhagem</dt><dd>{{ flock.genetic_line ?? 'Não informada' }}</dd></div>
              <div><dt>Sexo</dt><dd>{{ sexLabel(flock.sex) }}</dd></div>
              <div><dt>Aves recebidas</dt><dd>{{ number(flock.received_bird_count ?? flock.initial_bird_count) }}</dd></div>
              <div><dt>Aves alojadas</dt><dd>{{ number(flock.initial_bird_count) }}</dd></div>
              <div><dt>Mortalidade de transporte</dt><dd>{{ flock.transport_mortality }}</dd></div>
              <div><dt>Matrizeiro</dt><dd>{{ flock.breeder_farm ?? 'Não informado' }}</dd></div>
              <div><dt>Lote de matrizes</dt><dd>{{ flock.breeder_flock ?? 'Não informado' }}</dd></div>
              <div><dt>Incubatório</dt><dd>{{ flock.hatchery ?? 'Não informado' }}</dd></div>
              <div><dt>Eclosão</dt><dd>{{ dateLabel(flock.hatch_date) }}</dd></div>
              <div><dt>Retirada prevista</dt><dd>{{ dateLabel(flock.expected_withdrawal_date) }}</dd></div>
            </dl>
          </article>

          <article class="panel">
            <div class="panel__heading"><h2>Transporte e aviário</h2></div>
            <dl class="detail-list">
              <div><dt>Origem</dt><dd>{{ flock.source_location ?? 'Não informada' }}</dd></div>
              <div><dt>Referência</dt><dd>{{ flock.transport_reference ?? 'Não informada' }}</dd></div>
              <div><dt>Motorista</dt><dd>{{ flock.driver_name ?? 'Não informado' }}</dd></div>
              <div><dt>Veículo</dt><dd>{{ flock.vehicle_description ?? 'Não informado' }}</dd></div>
              <div><dt>Placa</dt><dd>{{ flock.vehicle_plate ?? 'Não informada' }}</dd></div>
              <div><dt>Tipo de cama</dt><dd>{{ flock.litter_type ?? 'Não informado' }}</dd></div>
              <div><dt>Condição inicial</dt><dd>{{ flock.litter_condition ?? 'Não informada' }}</dd></div>
              <div><dt>Último registro diário</dt><dd>{{ dateLabel(flock.metrics.last_record_date) }}</dd></div>
            </dl>
          </article>
        </div>
      </template>

      <template v-else-if="activeTab === 'timeline'">
        <section class="section-gap">
          <div class="section-heading"><div><p class="eyebrow">Histórico operacional</p><h2>Linha do tempo do lote</h2></div></div>
          <ol v-if="timeline.length" class="timeline">
            <li v-for="event in timeline" :key="`${event.event_type}-${event.id}`" class="timeline__item">
              <span class="timeline__marker" aria-hidden="true"></span>
              <div><time>{{ dateLabel(event.occurred_at, true) }}</time><h3>{{ event.title }}</h3><p v-if="event.description">{{ event.description }}</p><span class="badge">{{ event.event_type }}</span></div>
            </li>
          </ol>
          <EmptyState v-else title="Histórico vazio" description="Os eventos do ciclo aparecerão aqui." />
        </section>
      </template>

      <template v-else-if="activeTab === 'weights'">
        <section class="section-gap">
          <div class="section-heading"><div><p class="eyebrow">Desenvolvimento</p><h2>Pesagens registradas pelo granjeiro</h2><p>O técnico acompanha a evolução e pode solicitar uma nova pesagem quando necessário.</p></div></div>
          <div v-if="weights.length" class="table-card">
            <table><thead><tr><th>Data</th><th>Idade</th><th>Peso médio</th><th>Amostra</th><th>Machos</th><th>Fêmeas</th><th>Uniformidade</th></tr></thead><tbody><tr v-for="row in weights" :key="row.id"><td>{{ dateLabel(row.measurement_date) }}</td><td>{{ row.bird_age_days ?? '—' }} dias</td><td><strong>{{ decimal(row.average_weight_g, ' g') }}</strong></td><td>{{ row.sample_size ?? '—' }}</td><td>{{ decimal(row.male_average_weight_g, ' g') }}</td><td>{{ decimal(row.female_average_weight_g, ' g') }}</td><td>{{ decimal(row.uniformity_percentage, '%') }}</td></tr></tbody></table>
          </div>
          <EmptyState v-else title="Nenhuma pesagem" description="A pesagem será exibida quando o granjeiro registrar o resultado." />
        </section>
      </template>

      <template v-else-if="activeTab === 'feed'">
        <section class="section-gap">
          <div class="section-heading"><div><p class="eyebrow">Abastecimento</p><h2>Ração, silos e solicitações</h2></div></div>
          <div v-if="canManageTechnical" class="quick-action-grid">
            <button class="quick-action" type="button" @click="activeForm = activeForm === 'request' ? null : 'request'"><strong>Registrar pedido à logística</strong><span>O técnico define o tipo, a quantidade e a data necessária.</span></button>
          </div>
          <RouterLink v-else class="button" to="/feed">Atualizar ração do lote</RouterLink>

          <form v-if="activeForm === 'request' && canManageTechnical" class="panel form-grid form-grid--two" @submit.prevent="saveRequest">
            <div class="field"><label for="request-type">Tipo de ração</label><select id="request-type" v-model="requestForm.feed_type_id" required><option v-for="type in feedTypes" :key="type.id" :value="type.id">{{ type.name }}</option></select></div>
            <div class="field"><label for="request-quantity">Quantidade solicitada (kg)</label><input id="request-quantity" v-model.number="requestForm.requested_quantity_kg" type="number" min="1" step="1" required /></div>
            <div class="field"><label for="request-date">Data necessária</label><input id="request-date" v-model="requestForm.desired_delivery_date" type="date" required /></div>
            <div class="field"><label for="request-urgency">Prioridade operacional</label><select id="request-urgency" v-model="requestForm.urgency"><option value="NORMAL">Normal</option><option value="ATTENTION">Atenção</option><option value="URGENT">Urgente</option></select></div>
            <div class="field"><label for="request-current">Último estoque informado (kg)</label><input id="request-current" v-model.number="requestForm.current_stock_kg" type="number" min="0" step="1" /></div>
            <div class="field"><label for="request-reason">Observação</label><input id="request-reason" v-model="requestForm.reason" /></div>
            <div class="actions"><button class="button" :disabled="saving">Registrar pedido</button></div>
          </form>

          <div class="grid grid--two section-gap">
            <article class="panel"><div class="panel__heading"><h3>Estoque informado</h3></div><ul v-if="feed?.stocks.length" class="list"><li v-for="row in feed.stocks.slice(0, 6)" :key="row.id" class="list-item"><div class="list-item__header"><strong>{{ row.silo_name }} · {{ row.feed_type }}</strong><span class="badge">{{ row.data_quality }}</span></div><p>{{ decimal(row.quantity_kg, ' kg') }} · {{ dateLabel(row.measured_at, true) }}</p></li></ul><EmptyState v-else title="Sem estoque" description="Nenhuma atualização foi informada." /></article>
            <article class="panel"><div class="panel__heading"><h3>Solicitações</h3></div><ul v-if="feed?.requests.length" class="list"><li v-for="row in feed.requests" :key="row.id" class="list-item"><div class="list-item__header"><strong>{{ row.feed_type }} · {{ decimal(row.requested_quantity_kg, ' kg') }}</strong><span class="badge">{{ row.status }}</span></div><p>Entrega desejada: {{ dateLabel(row.desired_delivery_date) }} · {{ row.urgency }}</p></li></ul><EmptyState v-else title="Sem solicitações" description="Não existem pedidos para este lote." /></article>
          </div>
          <article class="panel"><div class="panel__heading"><h3>Entregas</h3></div><div v-if="feed?.deliveries.length" class="table-card table-card--embedded"><table><thead><tr><th>Data</th><th>Tipo</th><th>Quantidade</th><th>Status</th><th>Documento</th></tr></thead><tbody><tr v-for="row in feed.deliveries" :key="row.id"><td>{{ dateLabel(row.delivered_at ?? row.scheduled_for, true) }}</td><td>{{ row.feed_type }}</td><td>{{ decimal(row.quantity_kg, ' kg') }}</td><td>{{ row.status }}</td><td>{{ row.document_reference ?? '—' }}</td></tr></tbody></table></div><EmptyState v-else title="Sem entregas" description="Nenhuma entrega foi registrada." /></article>
        </section>
      </template>

      <template v-else-if="activeTab === 'routine'">
        <section class="section-gap">
          <div class="section-heading"><div><p class="eyebrow">Agenda e diário</p><h2>Rotina técnica do lote</h2></div></div>
          <div v-if="canManageTechnical" class="quick-action-grid quick-action-grid--three">
            <button class="quick-action" type="button" @click="activeForm = activeForm === 'diary' ? null : 'diary'"><strong>Registrar acompanhamento</strong><span>Diário do técnico</span></button>
            <button class="quick-action" type="button" @click="activeForm = activeForm === 'activity' ? null : 'activity'"><strong>Agendar atividade</strong><span>Visita, retorno ou coleta</span></button>
            <button class="quick-action" type="button" @click="activeForm = activeForm === 'necropsy' ? null : 'necropsy'"><strong>Registrar necropsia</strong><span>Achados e providências</span></button>
            <button class="quick-action" type="button" @click="activeForm = activeForm === 'swab' ? null : 'swab'"><strong>Agendar swab</strong><span>Coleta e protocolo</span></button>
            <button class="quick-action quick-action--danger" type="button" @click="activeForm = activeForm === 'closeout' ? null : 'closeout'"><strong>Fechar lote</strong><span>Consolidar e iniciar vazio</span></button>
          </div>

          <form v-if="activeForm === 'diary'" class="panel form-grid" @submit.prevent="saveDiary"><div class="form-grid form-grid--two"><div class="field"><label for="diary-type">Tipo</label><select id="diary-type" v-model="diaryForm.entry_type"><option value="OBSERVATION">Observação</option><option value="TECHNICAL_VISIT">Visita técnica</option><option value="REMOTE_FOLLOW_UP">Acompanhamento remoto</option><option value="GUIDANCE">Orientação</option><option value="PENDING_ACTION">Providência pendente</option><option value="FARM_WORKER_CONTACT">Contato com granjeiro</option></select></div><div class="field"><label for="diary-follow">Próximo retorno</label><input id="diary-follow" v-model="diaryForm.next_follow_up_at" type="datetime-local" /></div></div><div class="field"><label for="diary-description">Descrição</label><textarea id="diary-description" v-model="diaryForm.description" required /></div><div class="field"><label for="diary-findings">Constatações</label><textarea id="diary-findings" v-model="diaryForm.findings" /></div><div class="field"><label for="diary-actions">Providências</label><textarea id="diary-actions" v-model="diaryForm.actions_taken" /></div><button class="button" :disabled="saving">Salvar no diário</button></form>

          <form v-if="activeForm === 'activity'" class="panel form-grid form-grid--two" @submit.prevent="saveActivity"><div class="field"><label for="activity-title">Atividade</label><input id="activity-title" v-model="activityForm.title" required /></div><div class="field"><label for="activity-type">Tipo</label><input id="activity-type" v-model="activityForm.activity_type" required /></div><div class="field"><label for="activity-due">Prazo</label><input id="activity-due" v-model="activityForm.due_at" type="datetime-local" required /></div><div class="field"><label for="activity-priority">Prioridade</label><select id="activity-priority" v-model="activityForm.priority"><option value="NORMAL">Normal</option><option value="HIGH">Alta</option><option value="URGENT">Urgente</option></select></div><div class="field"><label for="activity-description">Descrição</label><textarea id="activity-description" v-model="activityForm.description" /></div><div class="actions"><button class="button" :disabled="saving">Agendar</button></div></form>

          <form v-if="activeForm === 'necropsy'" class="panel form-grid" @submit.prevent="saveNecropsy"><div class="form-grid form-grid--two"><div class="field"><label for="necropsy-date">Data e hora</label><input id="necropsy-date" v-model="necropsyForm.occurred_at" type="datetime-local" required /></div><div class="field"><label for="necropsy-reason">Motivo</label><select id="necropsy-reason" v-model="necropsyForm.reason"><option value="SCHEDULED">Programada</option><option value="MORTALITY_INCREASE">Aumento de mortalidade</option><option value="CLINICAL_OBSERVATION">Observação clínica</option><option value="FOLLOW_UP">Acompanhamento</option><option value="OTHER">Outro</option></select></div><div class="field"><label for="necropsy-birds">Aves avaliadas</label><input id="necropsy-birds" v-model.number="necropsyForm.birds_evaluated" type="number" min="1" required /></div><div class="field"><label for="necropsy-category">Categoria do achado</label><input id="necropsy-category" v-model="necropsyForm.category" placeholder="Sistema respiratório, digestivo..." /></div></div><div class="field"><label for="necropsy-finding">Descrição do achado</label><textarea id="necropsy-finding" v-model="necropsyForm.finding" /></div><div class="field"><label for="necropsy-conclusion">Conclusão técnica</label><textarea id="necropsy-conclusion" v-model="necropsyForm.technical_conclusion" /></div><div class="field"><label for="necropsy-samples">Amostras coletadas</label><input id="necropsy-samples" v-model="necropsyForm.samples_collected" /></div><div class="field"><label for="necropsy-follow">Providências e acompanhamento</label><textarea id="necropsy-follow" v-model="necropsyForm.recommended_follow_up" /></div><button class="button" :disabled="saving">Registrar necropsia</button></form>

          <form v-if="activeForm === 'swab'" class="panel form-grid form-grid--two" @submit.prevent="saveSwab"><div class="field"><label for="swab-date">Data programada</label><input id="swab-date" v-model="swabForm.scheduled_for" type="datetime-local" required /></div><div class="field"><label for="swab-count">Número de amostras</label><input id="swab-count" v-model.number="swabForm.sample_count" type="number" min="1" /></div><div class="field"><label for="swab-lab">Laboratório/destino</label><input id="swab-lab" v-model="swabForm.laboratory" /></div><div class="field"><label for="swab-protocol">Protocolo</label><input id="swab-protocol" v-model="swabForm.protocol_reference" /></div><div class="field"><label for="swab-notes">Observações</label><textarea id="swab-notes" v-model="swabForm.notes" /></div><div class="actions"><button class="button" :disabled="saving">Agendar coleta</button></div></form>

          <form v-if="activeForm === 'closeout'" class="panel panel--danger form-grid" @submit.prevent="closeFlock"><div class="panel__heading"><h3>Fechamento do lote</h3><p>Os indicadores serão consolidados e o checklist do período entre lotes será criado.</p></div><div class="form-grid form-grid--two"><div class="field"><label for="close-date">Data do fechamento</label><input id="close-date" v-model="closeoutForm.closed_on" type="date" required /></div><div class="field"><label for="next-placement">Próximo alojamento previsto</label><input id="next-placement" v-model="closeoutForm.expected_next_placement" type="date" /></div></div><div class="field"><label for="close-notes">Observações finais</label><textarea id="close-notes" v-model="closeoutForm.notes" /></div><button class="button button--danger" :disabled="saving">Confirmar fechamento</button></form>

          <div class="grid grid--two section-gap">
            <article class="panel"><div class="panel__heading"><h3>Cronograma</h3></div><ul v-if="activities.length" class="list"><li v-for="activity in activities" :key="activity.id" class="list-item"><div class="list-item__header"><div><strong>{{ activity.title }}</strong><p>{{ activity.all_day ? dateLabel(activity.due_at) : dateLabel(activity.due_at, true) }}</p></div><span :class="['badge', { 'badge--critical': activity.status !== 'COMPLETED' && new Date(activity.due_at) < new Date() }]">{{ activityStatus(activity.status) }}</span></div><p v-if="activity.description">{{ activity.description }}</p><p v-if="activity.execution_role === 'FARM_WORKER' && activity.status !== 'COMPLETED'" class="muted">Aguardando registro do granjeiro.</p><button v-if="activity.status !== 'COMPLETED' && activity.execution_role === 'TECHNICIAN' && canManageTechnical" class="button button--secondary button--small" type="button" @click="completeActivity(activity)">Registrar conclusão</button></li></ul><EmptyState v-else title="Sem atividades" description="O cronograma do lote aparecerá aqui." /></article>
            <article class="panel"><div class="panel__heading"><h3>Diário técnico</h3></div><ul v-if="diary.length" class="list"><li v-for="entry in diary" :key="entry.id" class="list-item"><div class="list-item__header"><strong>{{ entry.entry_type }}</strong><time>{{ dateLabel(entry.created_at, true) }}</time></div><p>{{ entry.description }}</p><p v-if="entry.actions_taken"><b>Providências:</b> {{ entry.actions_taken }}</p></li></ul><EmptyState v-else title="Diário vazio" description="Registre visitas, contatos e providências." /></article>
          </div>

          <div class="grid grid--two section-gap">
            <article class="panel"><div class="panel__heading"><h3>Necropsias</h3></div><ul v-if="necropsies.length" class="list"><li v-for="row in necropsies" :key="row.id" class="list-item"><div class="list-item__header"><strong>{{ dateLabel(row.occurred_at, true) }} · {{ row.bird_age_days }} dias</strong><span class="badge">{{ row.reason }}</span></div><p>{{ row.birds_evaluated }} ave(s) avaliada(s)</p><p v-if="row.technical_conclusion"><b>Conclusão:</b> {{ row.technical_conclusion }}</p><ul v-if="row.findings.length" class="reason-list"><li v-for="finding in row.findings" :key="finding.id">{{ finding.category }}: {{ finding.description }}</li></ul></li></ul><EmptyState v-else title="Sem necropsias" description="Nenhuma avaliação foi registrada." /></article>
            <article class="panel"><div class="panel__heading"><h3>Coletas de swab</h3></div><ul v-if="swabs.length" class="list"><li v-for="row in swabs" :key="row.id" class="list-item"><div class="list-item__header"><strong>{{ dateLabel(row.scheduled_for, true) }}</strong><span class="badge">{{ row.status }}</span></div><p>{{ row.collection_type }} · {{ row.sample_count ?? 'amostras não definidas' }}</p><p v-if="row.laboratory">Destino: {{ row.laboratory }}</p><button v-if="row.status !== 'COMPLETED' && canManageTechnical" class="button button--secondary button--small" type="button" @click="completeSwab(row)">Marcar como coletado</button></li></ul><EmptyState v-else title="Sem coletas" description="Nenhuma coleta foi programada." /></article>
          </div>
        </section>
      </template>
    </template>
  </section>
</template>
