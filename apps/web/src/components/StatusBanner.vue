<script setup lang="ts">
import { useConnectivityStore } from '@/stores/connectivity'

const connectivity = useConnectivityStore()
</script>

<template>
  <div class="status-banner" :class="{ 'status-banner--offline': !connectivity.online }" role="status" aria-live="polite">
    <span class="status-dot" aria-hidden="true"></span>
    <span>{{ connectivity.statusLabel }}</span>
    <button v-if="connectivity.online && connectivity.pending > 0" type="button" class="text-button" :disabled="connectivity.syncing" @click="connectivity.sync">
      Sincronizar agora
    </button>
  </div>
</template>
