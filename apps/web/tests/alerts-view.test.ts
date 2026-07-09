import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import AlertsView from '@/views/AlertsView.vue'
import { apiRequest } from '@/services/api'
import { useAuthStore } from '@/stores/auth'

vi.mock('@/services/api', () => ({ apiRequest: vi.fn() }))

describe('AlertsView', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.mocked(apiRequest).mockReset()
  })

  it('shows only actions allowed by the authenticated role', async () => {
    const auth = useAuthStore()
    auth.user = {
      id: '1', organization_id: '2', team_id: '3', full_name: 'Técnico',
      email: 'technician@example.com', roles: ['TECHNICIAN'],
    }
    vi.mocked(apiRequest).mockResolvedValueOnce([{
      id: 'alert-1', team_id: '3', farm_id: 'farm-1', poultry_house_id: null,
      flock_id: null, rule_id: 'rule-1', severity: 'CRITICAL', category: 'SANITARY',
      title: 'Alerta crítico', description: 'Revisão técnica necessária.', status: 'OPEN',
      requires_acknowledgement: true, acknowledged_at: null, resolved_at: null,
      metadata: {}, created_at: '2026-07-08T12:00:00Z',
    }])

    const wrapper = mount(AlertsView)
    await flushPromises()
    expect(wrapper.get('h1').text()).toBe('Alertas operacionais')
    expect(wrapper.text()).toContain('Confirmar recebimento')
    expect(wrapper.text()).not.toContain('Resolver alerta')
  })
})
