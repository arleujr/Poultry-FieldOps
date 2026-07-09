<script setup lang="ts">
defineProps<{ label: string; value: string | number; detail?: string; critical?: boolean }>()
</script>

<template>
  <article class="metric-card" :class="{ 'metric-card--critical': critical }">
    <p class="metric-card__label">{{ label }}</p>
    <strong class="metric-card__value">{{ value }}</strong>
    <p v-if="detail" class="metric-card__detail">{{ detail }}</p>
  </article>
</template>
