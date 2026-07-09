import { apiRequest, ApiError } from '@/services/api'
import {
  deleteQueuedRecord,
  listQueuedRecords,
  markQueueFailure,
  type QueuedDailyRecord,
} from '@/services/offline-db'
import type { DailyRecord } from '@/types/api'

export interface SyncResult {
  sent: number
  failed: number
  remaining: number
}

async function sendItem(item: QueuedDailyRecord): Promise<boolean> {
  try {
    await apiRequest<DailyRecord>('/daily-records', {
      method: 'POST',
      body: JSON.stringify(item.payload),
    })
    await deleteQueuedRecord(item.id)
    return true
  } catch (error) {
    if (error instanceof ApiError && error.status === 409) {
      await deleteQueuedRecord(item.id)
      return true
    }
    await markQueueFailure(item.id, error instanceof Error ? error.message : 'Falha desconhecida')
    return false
  }
}

export async function synchronizeDailyRecords(): Promise<SyncResult> {
  if (!navigator.onLine) {
    const remaining = (await listQueuedRecords()).length
    return { sent: 0, failed: 0, remaining }
  }
  const queue = await listQueuedRecords()
  let sent = 0
  let failed = 0
  for (const item of queue) {
    if (await sendItem(item)) sent += 1
    else failed += 1
  }
  return { sent, failed, remaining: (await listQueuedRecords()).length }
}
