<script setup lang="ts">
import { computed } from 'vue'

interface Point {
  date: string
  value: number | null
}

const props = defineProps<{
  title: string
  unit: string
  points: Point[]
}>()

const maximum = computed(() => Math.max(0, ...props.points.flatMap((point) => (point.value === null ? [] : [point.value]))))

function barHeight(value: number | null): string {
  if (value === null) return '0%'
  if (maximum.value === 0) return '4%'
  return `${Math.max(4, (value / maximum.value) * 100)}%`
}

function dateLabel(value: string): string {
  return new Date(`${value}T12:00:00`).toLocaleDateString('pt-BR', { day: '2-digit', month: '2-digit' })
}
</script>

<template>
  <figure class="trend-card">
    <figcaption>{{ title }}</figcaption>
    <div class="trend-chart" role="list" :aria-label="`${title}. Valores em ${unit}.`">
      <div
        v-for="point in points"
        :key="point.date"
        class="trend-chart__point"
        role="listitem"
        :aria-label="`${dateLabel(point.date)}: ${point.value === null ? 'sem dado' : `${point.value} ${unit}`}`"
      >
        <span class="trend-chart__value">{{ point.value === null ? '—' : point.value }}</span>
        <span class="trend-chart__track" aria-hidden="true">
          <span
            class="trend-chart__bar"
            :class="{ 'trend-chart__bar--missing': point.value === null }"
            :style="{ height: barHeight(point.value) }"
          ></span>
        </span>
        <small>{{ dateLabel(point.date) }}</small>
      </div>
    </div>
  </figure>
</template>
