import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError, apiRequest } from '@/services/api'
import { deleteQueuedRecord, enqueueDailyRecord, listQueuedRecords } from '@/services/offline-db'
import { synchronizeDailyRecords } from '@/services/sync'
import type { DailyRecordPayload } from '@/types/api'

vi.mock('@/services/api', async (importOriginal) => {
  const original = await importOriginal<typeof import('@/services/api')>()
  return { ...original, apiRequest: vi.fn() }
})

const payload: DailyRecordPayload = {
  flock_id: '00000000-0000-4000-8000-000000000001',
  poultry_house_id: '00000000-0000-4000-8000-000000000002',
  record_date: '2026-07-08',
  mortality_count: 2,
  cull_count: 0,
  source: 'APP',
  confirmation_status: 'CONFIRMED',
  client_generated_id: '00000000-0000-4000-8000-000000000010',
  idempotency_key: 'app:00000000-0000-4000-8000-000000000010',
}

describe('offline synchronization', () => {
  beforeEach(async () => {
    for (const item of await listQueuedRecords()) await deleteQueuedRecord(item.id)
    Object.defineProperty(navigator, 'onLine', { configurable: true, value: true })
    vi.mocked(apiRequest).mockReset()
  })

  it('removes a queued item after a successful idempotent replay', async () => {
    await enqueueDailyRecord(payload)
    vi.mocked(apiRequest).mockResolvedValue({})
    const result = await synchronizeDailyRecords()
    expect(result).toEqual({ sent: 1, failed: 0, remaining: 0 })
  })

  it('treats a confirmed uniqueness conflict as already synchronized', async () => {
    await enqueueDailyRecord(payload)
    vi.mocked(apiRequest).mockRejectedValue(new ApiError('Registro já confirmado.', 409))
    const result = await synchronizeDailyRecords()
    expect(result.sent).toBe(1)
    expect(await listQueuedRecords()).toHaveLength(0)
  })
})
