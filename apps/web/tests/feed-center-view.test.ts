import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import FeedCenterView from '@/views/FeedCenterView.vue'
import { apiRequest } from '@/services/api'
import { useAuthStore } from '@/stores/auth'

vi.mock('@/services/api', () => ({ apiRequest: vi.fn() }))

const response = {
  role: 'TECHNICIAN',
  summary: {
    open_requests: 2,
    urgent_requests: 1,
    overdue_requests: 1,
    scheduled_deliveries: 1,
    deliveries_due_today: 1,
    low_stock: 1,
    stale_stock: 1,
  },
  low_stock_threshold_kg: '1500',
  farms: [{ id: 'farm-1', name: 'Granja Boa Esperança' }],
  requests: [{
    id: 'request-1', farm_id: 'farm-1', farm_name: 'Granja Boa Esperança',
    poultry_house_name: 'Aviário 2', flock_id: 'flock-1', flock_code: '2026-014',
    bird_age_days: 24, silo_id: 'silo-1', silo_name: 'Silo principal',
    feed_type_id: 'feed-1', feed_type: 'Ração crescimento', requested_quantity_kg: '5000',
    current_stock_kg: '900', desired_delivery_date: '2026-07-08', urgency: 'URGENT',
    status: 'SUBMITTED', reason: 'Estoque abaixo do limite.', requested_by: 'worker-1',
    requested_by_name: 'Responsável da granja', reviewed_by_name: null,
    created_at: '2026-07-07T09:00:00Z', overdue: true, linked_delivery_id: null,
    delivery_status: null, scheduled_for: null, can_schedule: true, can_review: true,
    can_cancel: true,
  }],
  deliveries: [{
    id: 'delivery-1', farm_id: 'farm-1', farm_name: 'Granja Boa Esperança',
    flock_id: 'flock-1', flock_code: '2026-014', poultry_house_name: 'Aviário 2',
    silo_id: 'silo-1', silo_name: 'Silo principal', feed_type: 'Ração crescimento',
    quantity_kg: '5000', scheduled_for: '2026-07-09T14:00:00Z', delivered_at: null,
    status: 'SCHEDULED', source_reference: 'ROTA-14', document_reference: null,
    notes: null, can_confirm: true,
  }],
  stocks: [{
    id: 'stock-1', farm_id: 'farm-1', farm_name: 'Granja Boa Esperança',
    flock_id: 'flock-1', flock_code: '2026-014', poultry_house_name: 'Aviário 2',
    silo_id: 'silo-1', silo_name: 'Silo principal', capacity_kg: '12000',
    feed_type: 'Ração crescimento', quantity_kg: '900', stock_percentage: '7.5',
    measured_at: '2026-07-06T08:00:00Z', measurement_method: 'ESTIMATED',
    data_quality: 'ESTIMATED', low_stock: true, stale: true, notes: null,
  }],
}

describe('FeedCenterView', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    const auth = useAuthStore()
    auth.user = {
      id: 'tech-1', organization_id: 'org-1', team_id: 'team-1', full_name: 'Técnico',
      email: 'technician@example.com', roles: ['TECHNICIAN'],
    }
    vi.mocked(apiRequest).mockReset()
  })

  it('renders requests, stock risks, and scheduled deliveries', async () => {
    vi.mocked(apiRequest).mockResolvedValueOnce(response)
    const wrapper = mount(FeedCenterView, {
      global: { stubs: { RouterLink: { template: '<a><slot /></a>' } } },
    })
    await flushPromises()

    expect(wrapper.text()).toContain('Acompanhamento de ração')
    expect(wrapper.text()).toContain('Granja Boa Esperança')
    expect(wrapper.text()).toContain('5.000 kg')
    expect(wrapper.text()).toContain('Estoque baixo')
    expect(wrapper.text()).toContain('Pedidos com data vencida')
    expect(wrapper.text()).toContain('Confirmar recebimento')
  })

  it('programs a delivery with the request context', async () => {
    vi.mocked(apiRequest)
      .mockResolvedValueOnce(response)
      .mockResolvedValueOnce({ request_id: 'request-1', request_status: 'SCHEDULED' })
      .mockResolvedValueOnce({ ...response, requests: [], deliveries: response.deliveries })

    const wrapper = mount(FeedCenterView, {
      global: { stubs: { RouterLink: { template: '<a><slot /></a>' } } },
    })
    await flushPromises()

    const scheduleButton = wrapper.findAll('button').find((button) => button.text() === 'Programar entrega')
    expect(scheduleButton).toBeDefined()
    await scheduleButton!.trigger('click')
    await wrapper.find('input[id="schedule-quantity-request-1"]').setValue('5200')
    await wrapper.find('input[id="schedule-ref-request-1"]').setValue('ROTA-15')
    await wrapper.find('textarea[id="schedule-note-request-1"]').setValue('Entrega confirmada na rota regional.')
    await wrapper.find('form.feed-action-form').trigger('submit')
    await flushPromises()

    const call = vi.mocked(apiRequest).mock.calls.find(([path]) => path === '/feed-center/requests/request-1/schedule')
    expect(call).toBeDefined()
    expect(call?.[1]).toMatchObject({ method: 'POST' })
    const body = JSON.parse(String(call?.[1]?.body))
    expect(body.quantity_kg).toBe(5200)
    expect(body.source_reference).toBe('ROTA-15')
    expect(body.note).toBe('Entrega confirmada na rota regional.')
    expect(wrapper.text()).toContain('Entrega programada.')
  })
})
