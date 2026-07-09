import { computed, onMounted, onUnmounted, ref } from 'vue'
import { defineStore } from 'pinia'
import { listQueuedRecords } from '@/services/offline-db'
import { synchronizeDailyRecords } from '@/services/sync'

export const useConnectivityStore = defineStore('connectivity', () => {
  const online = ref(navigator.onLine)
  const syncing = ref(false)
  const pending = ref(0)
  const lastSyncAt = ref<string | null>(null)
  const lastError = ref<string | null>(null)
  const statusLabel = computed(() => {
    if (!online.value) return 'Sem conexão'
    if (syncing.value) return 'Sincronizando'
    if (pending.value > 0) return `${pending.value} pendente${pending.value === 1 ? '' : 's'}`
    return 'Sincronizado'
  })

  async function refreshPending(): Promise<void> {
    pending.value = (await listQueuedRecords()).length
  }

  async function sync(): Promise<void> {
    if (syncing.value) return
    syncing.value = true
    lastError.value = null
    try {
      const result = await synchronizeDailyRecords()
      pending.value = result.remaining
      lastSyncAt.value = new Date().toISOString()
      if (result.failed > 0) lastError.value = `${result.failed} registro(s) não puderam ser enviados.`
    } finally {
      syncing.value = false
    }
  }

  function handleOnline(): void {
    online.value = true
    void sync()
  }

  function handleOffline(): void {
    online.value = false
  }

  onMounted(() => {
    window.addEventListener('online', handleOnline)
    window.addEventListener('offline', handleOffline)
    void refreshPending()
    if (online.value) void sync()
  })

  onUnmounted(() => {
    window.removeEventListener('online', handleOnline)
    window.removeEventListener('offline', handleOffline)
  })

  return { online, syncing, pending, lastSyncAt, lastError, statusLabel, refreshPending, sync }
})
