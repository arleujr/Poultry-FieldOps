<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import EmptyState from '@/components/EmptyState.vue'
import MetricCard from '@/components/MetricCard.vue'
import { apiRequest } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import type { FieldDashboard, FieldFlock, ManagerDashboard, TechnicianDashboard } from '@/types/api'

const auth = useAuthStore()
const data = ref<FieldDashboard | null>(null)
const loading = ref(true)
const error = ref<string | null>(null)

const greeting = computed(() => {
  const hour = new Date().getHours()
  if (hour < 12) return 'Bom dia'
  if (hour < 18) return 'Boa tarde'
  return 'Boa noite'
})

const technicianData = computed(() => data.value?.role === 'TECHNICIAN' ? data.value as TechnicianDashboard : null)
const managerData = computed(() => data.value?.role === 'MANAGER' ? data.value as ManagerDashboard : null)

function number(value: number | string | null | undefined, maximumFractionDigits = 0): string {
  if (value === null || value === undefined) return 'Sem dado'
  return new Intl.NumberFormat('pt-BR', { maximumFractionDigits }).format(Number(value))
}

function dateLabel(value: string | null | undefined): string {
  if (!value) return 'Sem registro'
  const date = value.includes('T') ? new Date(value) : new Date(`${value}T12:00:00`)
  return date.toLocaleDateString('pt-BR')
}

function ageLabel(flock: FieldFlock): string {
  return `${flock.metrics.bird_age_days} dias`
}

function priorityClass(flock: FieldFlock): string {
  if ((flock.priority_score ?? 0) >= 80) return 'priority-card priority-card--urgent'
  if ((flock.priority_score ?? 0) >= 30) return 'priority-card priority-card--attention'
  return 'priority-card'
}

function weightLabel(flock: FieldFlock | null): string {
  if (!flock?.metrics.latest_weight_g) return 'Sem pesagem'
  return `${number(flock.metrics.latest_weight_g, 0)} g`
}

async function load(): Promise<void> {
  loading.value = true
  error.value = null
  try {
    data.value = await apiRequest<FieldDashboard>('/field/dashboard')
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : 'Não foi possível carregar o painel.'
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<template>
  <section>
    <header class="page-heading page-heading--with-action">
      <div>
        <p class="eyebrow">Operação de campo</p>
        <h1>{{ greeting }}, {{ auth.user?.full_name.split(' ')[0] }}</h1>
        <p v-if="auth.hasRole('TECHNICIAN')">Veja primeiro as granjas que precisam da sua atenção.</p>
        <p v-else-if="auth.hasRole('FARM_WORKER')">Registre a rotina do lote de forma rápida e acompanhe os próximos compromissos.</p>
        <p v-else>Acompanhe a operação dentro do seu escopo.</p>
      </div>
      <RouterLink v-if="auth.hasRole('ADMIN', 'TECHNICIAN')" class="button" to="/flocks/new">Cadastrar lote</RouterLink>
    </header>

    <aside class="demo-notice" aria-label="Aviso de demonstração">
      Ambiente demonstrativo: todos os nomes e dados apresentados são fictícios.
    </aside>

    <p v-if="loading" role="status">Carregando a operação...</p>
    <article v-else-if="error" class="panel">
      <p class="error-message" role="alert">{{ error }}</p>
      <button type="button" class="button button--secondary" @click="load">Tentar novamente</button>
    </article>

    <template v-else-if="technicianData">
      <div class="metrics-grid metrics-grid--operations">
        <MetricCard label="Granjas sob responsabilidade" :value="technicianData.summary.assigned_farms" />
        <MetricCard label="Lotes ativos" :value="technicianData.summary.active_flocks" />
        <MetricCard label="Aves sob acompanhamento" :value="number(technicianData.summary.estimated_live_birds)" detail="Estimativa atual dos lotes ativos" />
        <MetricCard label="Mortalidade acumulada" :value="number(technicianData.summary.cumulative_mortality)" detail="Soma dos lotes ativos" />
        <MetricCard label="Refugagem acumulada" :value="number(technicianData.summary.cumulative_culls)" detail="Soma dos lotes ativos" />
        <MetricCard label="Relatos aguardando atenção" :value="technicianData.summary.open_occurrences" :critical="technicianData.summary.open_occurrences > 0" />
        <MetricCard label="Registros de hoje pendentes" :value="technicianData.summary.missing_records" :critical="technicianData.summary.missing_records > 0" />
        <MetricCard label="Atividades vencidas" :value="technicianData.summary.overdue_activities" :critical="technicianData.summary.overdue_activities > 0" />
        <MetricCard label="Silos abaixo do limite" :value="technicianData.summary.low_feed_stock" />
        <MetricCard label="Pedidos de ração em aberto" :value="technicianData.summary.pending_feed_requests" />
      </div>

      <div class="grid grid--two section-gap">
        <article class="panel operational-highlight">
          <p class="eyebrow">Resumo da carteira</p>
          <h2>{{ number(technicianData.summary.estimated_live_birds) }} aves em acompanhamento</h2>
          <p>{{ technicianData.summary.activities_due_today }} atividade(s) previstas para hoje em {{ technicianData.summary.assigned_farms }} granja(s).</p>
          <div class="actions">
            <RouterLink class="button" to="/agenda">Abrir agenda</RouterLink>
            <RouterLink class="button button--secondary" to="/farms">Abrir minhas granjas</RouterLink>
            <RouterLink class="button button--secondary" to="/occurrences">Ver relatos</RouterLink>
          </div>
        </article>

        <article class="panel">
          <div class="panel__heading"><h2>Destaques dos lotes</h2></div>
          <dl class="review-list">
            <div>
              <dt>Lote mais velho</dt>
              <dd v-if="technicianData.oldest_flock">{{ technicianData.oldest_flock.farm_name }} · {{ ageLabel(technicianData.oldest_flock) }}</dd>
              <dd v-else>Sem lote ativo</dd>
            </div>
            <div>
              <dt>Lote mais novo</dt>
              <dd v-if="technicianData.youngest_flock">{{ technicianData.youngest_flock.farm_name }} · {{ ageLabel(technicianData.youngest_flock) }}</dd>
              <dd v-else>Sem lote ativo</dd>
            </div>
            <div>
              <dt>Maior peso médio registrado</dt>
              <dd v-if="technicianData.heaviest_flock">{{ technicianData.heaviest_flock.farm_name }} · {{ weightLabel(technicianData.heaviest_flock) }}</dd>
              <dd v-else>Sem pesagem</dd>
            </div>
          </dl>
        </article>
      </div>

      <section class="section-gap" aria-labelledby="priority-title">
        <div class="section-heading">
          <div><p class="eyebrow">Fila de atenção</p><h2 id="priority-title">Granjas por prioridade</h2></div>
          <RouterLink to="/farms" class="text-link">Ver todas</RouterLink>
        </div>

        <div v-if="technicianData.priority_flocks.length" class="priority-list">
          <RouterLink v-for="flock in technicianData.priority_flocks.slice(0, 12)" :key="flock.id" :to="`/flocks/${flock.id}`" :class="priorityClass(flock)">
            <div class="priority-card__top">
              <div>
                <strong>{{ flock.farm_name }}</strong>
                <span>{{ flock.poultry_house_name }} · {{ flock.code }} · {{ ageLabel(flock) }}</span>
              </div>
              <span class="badge" :class="{ 'badge--critical': (flock.priority_score ?? 0) >= 80 }">
                {{ (flock.priority_score ?? 0) >= 80 ? 'Ver agora' : (flock.priority_score ?? 0) >= 30 ? 'Atenção' : 'Sem pendência crítica' }}
              </span>
            </div>
            <div class="priority-card__metrics">
              <span><b>{{ number(flock.metrics.estimated_live_birds) }}</b> aves estimadas</span>
              <span><b>{{ flock.latest_mortality ?? '—' }}</b> mortes no último registro</span>
              <span><b>{{ number(flock.metrics.cumulative_mortality) }}</b> mortes acumuladas</span>
              <span><b>{{ flock.metrics.mortality_percentage ? `${number(flock.metrics.mortality_percentage, 2)}%` : '—' }}</b> mortalidade acumulada</span>
              <span><b>{{ flock.metrics.latest_weight_g ? `${number(flock.metrics.latest_weight_g)} g` : '—' }}</b> último peso</span>
              <span><b>{{ flock.metrics.feed_stock_kg ? `${number(flock.metrics.feed_stock_kg)} kg` : '—' }}</b> último estoque</span>
            </div>
            <ul v-if="flock.priority_reasons?.length" class="reason-list"><li v-for="reason in flock.priority_reasons" :key="reason">{{ reason }}</li></ul>
            <p v-else class="muted">Último registro: {{ dateLabel(flock.metrics.last_record_date) }}</p>
          </RouterLink>
        </div>
        <EmptyState v-else title="Nenhum lote ativo" description="Cadastre um lote para iniciar o acompanhamento." />
      </section>
    </template>

    <template v-else-if="data?.role === 'FARM_WORKER'">
      <div v-if="data.flocks.length" class="farm-worker-home">
        <article v-for="flock in data.flocks" :key="flock.id" class="panel flock-hero">
          <div>
            <p class="eyebrow">Lote atual</p>
            <h2>{{ flock.farm_name }} · {{ flock.poultry_house_name }}</h2>
            <p>{{ flock.code }} · {{ flock.metrics.bird_age_days }} dias · {{ flock.genetic_line ?? 'Linhagem não informada' }}</p>
          </div>
          <div class="metrics-grid metrics-grid--compact">
            <MetricCard label="Aves estimadas no lote" :value="number(flock.metrics.estimated_live_birds)" />
            <MetricCard label="Mortalidade acumulada" :value="number(flock.metrics.cumulative_mortality)" :detail="flock.metrics.mortality_percentage ? `${number(flock.metrics.mortality_percentage, 2)}% das aves alojadas` : 'Percentual ainda não calculado'" />
            <MetricCard label="Refugagem acumulada" :value="number(flock.metrics.cumulative_culls)" />
            <MetricCard label="Último peso" :value="flock.metrics.latest_weight_g ? `${number(flock.metrics.latest_weight_g)} g` : 'Sem pesagem'" />
            <MetricCard label="Último estoque informado" :value="flock.metrics.feed_stock_kg ? `${number(flock.metrics.feed_stock_kg)} kg` : 'Sem informação'" :detail="flock.metrics.feed_stock_measured_at ? dateLabel(flock.metrics.feed_stock_measured_at) : 'Nenhuma atualização registrada'" />
          </div>
          <div class="quick-action-grid">
            <RouterLink class="quick-action" to="/daily-record"><strong>Registrar mortalidade</strong><span>Mortalidade e refugagem de hoje</span></RouterLink>
            <RouterLink class="quick-action" to="/weighing"><strong>Registrar pesagem</strong><span>Nos dias combinados com o técnico</span></RouterLink>
            <RouterLink class="quick-action" to="/feed"><strong>Atualizar ração</strong><span>Chegada ou nível atual do silo</span></RouterLink>
            <RouterLink class="quick-action" to="/occurrences"><strong>Informar um problema</strong><span>Descrição, foto ou áudio</span></RouterLink>
          </div>
        </article>
      </div>
      <EmptyState v-else title="Nenhum lote atribuído" description="Procure o técnico responsável pela granja." />

      <section v-if="data.pending_activities.length" class="section-gap">
        <div class="section-heading"><div><p class="eyebrow">Próximos compromissos</p><h2>Atividades do lote</h2></div><RouterLink to="/agenda" class="text-link">Abrir todas</RouterLink></div>
        <ul class="list">
          <li v-for="activity in data.pending_activities" :key="activity.id" class="list-item">
            <div class="list-item__header"><strong>{{ activity.title }}</strong><span class="badge">{{ activity.priority === 'URGENT' ? 'Urgente' : 'Programada' }}</span></div>
            <p>{{ activity.farm_name }} · {{ dateLabel(activity.due_at) }}</p>
          </li>
        </ul>
      </section>
    </template>

    <template v-else-if="managerData">
      <article class="panel">
        <p class="eyebrow">Visão da equipe</p>
        <h2>Módulo em validação</h2>
        <p>O painel do gerente será aprofundado depois que os fluxos do granjeiro e do técnico estiverem validados. A estrutura atual mantém apenas uma visão resumida da equipe.</p>
        <dl class="review-list section-gap">
          <div><dt>Técnicos</dt><dd>{{ managerData.summary.technicians }}</dd></div>
          <div><dt>Granjas</dt><dd>{{ managerData.summary.farms }}</dd></div>
          <div><dt>Aves estimadas em acompanhamento</dt><dd>{{ number(managerData.summary.estimated_live_birds) }}</dd></div>
        </dl>
      </article>
    </template>

    <EmptyState v-else title="Painel indisponível" description="Não há informações disponíveis para este perfil." />
  </section>
</template>
