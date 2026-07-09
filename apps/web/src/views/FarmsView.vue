<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import EmptyState from '@/components/EmptyState.vue'
import { apiRequest } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import type { FieldFarm, FieldFlock } from '@/types/api'

const auth = useAuthStore()
const farms = ref<FieldFarm[]>([])
const flocks = ref<FieldFlock[]>([])
const loading = ref(true)
const error = ref<string | null>(null)
const search = ref('')
const filter = ref<'ALL' | 'ATTENTION' | 'MISSING' | 'NORMAL'>('ALL')

const filteredFlocks = computed(() => {
  const query = search.value.trim().toLocaleLowerCase('pt-BR')
  return flocks.value.filter((flock) => {
    const matchesSearch = !query || [flock.farm_name, flock.poultry_house_name, flock.code, flock.genetic_line ?? '']
      .some((value) => value.toLocaleLowerCase('pt-BR').includes(query))
    if (!matchesSearch) return false
    if (filter.value === 'ATTENTION') return (flock.priority_score ?? 0) >= 30 || flock.metrics.overdue_activities > 0
    if (filter.value === 'MISSING') return flock.metrics.last_record_date !== new Date().toISOString().slice(0, 10)
    if (filter.value === 'NORMAL') return (flock.priority_score ?? 0) < 30 && flock.metrics.overdue_activities === 0
    return true
  })
})

function number(value: number): string {
  return new Intl.NumberFormat('pt-BR').format(value)
}

function sexLabel(value: FieldFlock['sex']): string {
  return { MALE: 'Macho', FEMALE: 'Fêmea', MIXED: 'Misto' }[value]
}

async function load(): Promise<void> {
  loading.value = true
  error.value = null
  try {
    const [farmRows, flockRows] = await Promise.all([
      apiRequest<FieldFarm[]>('/field/farms'),
      apiRequest<FieldFlock[]>('/field/flocks?status_filter=ACTIVE'),
    ])
    farms.value = farmRows
    flocks.value = flockRows
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : 'Não foi possível carregar as granjas.'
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
        <p class="eyebrow">Carteira de campo</p>
        <h1>Granjas e lotes</h1>
        <p>Acesse a identidade, os indicadores e o histórico completo de cada lote.</p>
      </div>
      <RouterLink v-if="auth.hasRole('ADMIN', 'MANAGER', 'TECHNICIAN')" class="button" to="/flocks/new">Novo lote</RouterLink>
    </header>

    <article class="panel filters-panel">
      <div class="field">
        <label for="farm-search">Buscar</label>
        <input id="farm-search" v-model="search" type="search" placeholder="Granja, aviário, lote ou linhagem" />
      </div>
      <div class="field">
        <label for="farm-filter">Situação</label>
        <select id="farm-filter" v-model="filter">
          <option value="ALL">Todas</option>
          <option value="ATTENTION">Precisam de atenção</option>
          <option value="MISSING">Sem registro hoje</option>
          <option value="NORMAL">Operação regular</option>
        </select>
      </div>
    </article>

    <p v-if="loading" role="status">Carregando granjas...</p>
    <article v-else-if="error" class="panel">
      <p class="error-message">{{ error }}</p>
      <button type="button" class="button button--secondary" @click="load">Tentar novamente</button>
    </article>

    <template v-else>
      <div class="portfolio-summary">
        <span><strong>{{ farms.length }}</strong> granjas</span>
        <span><strong>{{ flocks.length }}</strong> lotes ativos</span>
        <span><strong>{{ number(flocks.reduce((total, flock) => total + flock.metrics.estimated_live_birds, 0)) }}</strong> aves estimadas</span>
      </div>

      <div v-if="filteredFlocks.length" class="farm-grid section-gap">
        <RouterLink v-for="flock in filteredFlocks" :key="flock.id" :to="`/flocks/${flock.id}`" class="farm-card">
          <div class="farm-card__header">
            <div>
              <p class="eyebrow">{{ flock.farm_name }}</p>
              <h2>{{ flock.poultry_house_name }}</h2>
              <p>{{ flock.code }} · {{ flock.genetic_line ?? 'Sem linhagem' }} · {{ sexLabel(flock.sex) }}</p>
            </div>
            <span class="age-pill">{{ flock.metrics.bird_age_days }} dias</span>
          </div>

          <div class="farm-card__numbers">
            <div><span>Aves estimadas</span><strong>{{ number(flock.metrics.estimated_live_birds) }}</strong></div>
            <div><span>Mortalidade</span><strong>{{ flock.metrics.mortality_percentage !== null ? `${Number(flock.metrics.mortality_percentage).toLocaleString('pt-BR', { maximumFractionDigits: 2 })}%` : '—' }}</strong></div>
            <div><span>Último peso</span><strong>{{ flock.metrics.latest_weight_g !== null ? `${number(Number(flock.metrics.latest_weight_g))} g` : '—' }}</strong></div>
            <div><span>Estoque</span><strong>{{ flock.metrics.feed_stock_kg !== null ? `${number(Number(flock.metrics.feed_stock_kg))} kg` : '—' }}</strong></div>
          </div>

          <div class="farm-card__footer">
            <span v-if="flock.metrics.overdue_activities" class="badge badge--critical">{{ flock.metrics.overdue_activities }} atividade(s) vencida(s)</span>
            <span v-else-if="(flock.priority_score ?? 0) >= 30" class="badge">Precisa de atenção</span>
            <span v-else class="badge">Acompanhamento regular</span>
            <span class="text-link">Abrir lote →</span>
          </div>
        </RouterLink>
      </div>
      <EmptyState v-else title="Nenhum lote encontrado" description="Ajuste a busca ou cadastre um novo lote." />
    </template>
  </section>
</template>
