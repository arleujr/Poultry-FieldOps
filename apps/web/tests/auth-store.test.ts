import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it } from 'vitest'
import { useAuthStore } from '@/stores/auth'
import type { UserProfile } from '@/types/api'

const profile: UserProfile = {
  id: '00000000-0000-4000-8000-000000000001',
  organization_id: '00000000-0000-4000-8000-000000000002',
  team_id: null,
  full_name: 'Admin Demo',
  email: 'admin@example.com',
  roles: ['ADMIN'],
}

describe('authentication role checks', () => {
  beforeEach(() => setActivePinia(createPinia()))

  it('uses the authenticated profile for role visibility', () => {
    const store = useAuthStore()
    store.user = profile
    expect(store.hasRole('ADMIN')).toBe(true)
    expect(store.hasRole('FARM_WORKER', 'TECHNICIAN')).toBe(false)
    expect(store.primaryRole).toBe('ADMIN')
  })
})
