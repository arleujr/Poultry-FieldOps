import { openDB, type DBSchema, type IDBPDatabase } from 'idb'
import type { DailyRecordPayload } from '@/types/api'

export type QueueStatus = 'PENDING' | 'SYNCING' | 'FAILED'

export interface QueuedDailyRecord {
  id: string
  payload: DailyRecordPayload
  status: QueueStatus
  attempts: number
  lastError: string | null
  createdAt: string
  updatedAt: string
}

interface FieldOpsDb extends DBSchema {
  dailyRecordQueue: {
    key: string
    value: QueuedDailyRecord
    indexes: { 'by-status': QueueStatus }
  }
  drafts: {
    key: string
    value: { id: string; payload: Partial<DailyRecordPayload>; updatedAt: string }
  }
}

let database: Promise<IDBPDatabase<FieldOpsDb>> | null = null

function db(): Promise<IDBPDatabase<FieldOpsDb>> {
  database ??= openDB<FieldOpsDb>('poultry-fieldops', 1, {
    upgrade(store) {
      const queue = store.createObjectStore('dailyRecordQueue', { keyPath: 'id' })
      queue.createIndex('by-status', 'status')
      store.createObjectStore('drafts', { keyPath: 'id' })
    },
  })
  return database
}

export async function enqueueDailyRecord(payload: DailyRecordPayload): Promise<void> {
  const now = new Date().toISOString()
  await (await db()).put('dailyRecordQueue', {
    id: payload.client_generated_id,
    payload,
    status: 'PENDING',
    attempts: 0,
    lastError: null,
    createdAt: now,
    updatedAt: now,
  })
}

export async function listQueuedRecords(): Promise<QueuedDailyRecord[]> {
  return (await db()).getAll('dailyRecordQueue')
}

export async function deleteQueuedRecord(id: string): Promise<void> {
  await (await db()).delete('dailyRecordQueue', id)
}

export async function markQueueFailure(id: string, error: string): Promise<void> {
  const databaseInstance = await db()
  const item = await databaseInstance.get('dailyRecordQueue', id)
  if (!item) return
  item.status = 'FAILED'
  item.attempts += 1
  item.lastError = error
  item.updatedAt = new Date().toISOString()
  await databaseInstance.put('dailyRecordQueue', item)
}

export async function saveDraft(id: string, payload: Partial<DailyRecordPayload>): Promise<void> {
  await (await db()).put('drafts', { id, payload, updatedAt: new Date().toISOString() })
}

export async function loadDraft(id: string): Promise<Partial<DailyRecordPayload> | null> {
  return (await (await db()).get('drafts', id))?.payload ?? null
}

export async function removeDraft(id: string): Promise<void> {
  await (await db()).delete('drafts', id)
}
