<script setup lang="ts">
defineProps<{ title: string; description: string }>()
</script>

<template>
  <div class="empty-state" role="status">
    <strong>{{ title }}</strong>
    <p>{{ description }}</p>
  </div>
</template>
