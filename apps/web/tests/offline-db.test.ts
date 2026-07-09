import { beforeEach, describe, expect, it } from 'vitest'
import { deleteDB } from 'idb'
import { enqueueDailyRecord, listQueuedRecords } from '@/services/offline-db'
import type { DailyRecordPayload } from '@/types/api'

function record(id: string): DailyRecordPayload {
  return {
    flock_id: '00000000-0000-4000-8000-000000000001',
    poultry_house_id: '00000000-0000-4000-8000-000000000002',
    record_date: '2026-07-08',
    mortality_count: 10,
    cull_count: 0,
    source: 'APP',
    confirmation_status: 'CONFIRMED',
    client_generated_id: id,
    idempotency_key: `app:${id}`,
  }
}

describe('offline daily record queue', () => {
  beforeEach(async () => {
    await deleteDB('poultry-fieldops')
  })

  it('uses client_generated_id as the stable deduplication key', async () => {
    const id = '00000000-0000-4000-8000-000000000010'
    await enqueueDailyRecord(record(id))
    await enqueueDailyRecord(record(id))
    const queue = await listQueuedRecords()
    expect(queue).toHaveLength(1)
    expect(queue[0]?.payload.idempotency_key).toBe(`app:${id}`)
  })
})
