import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import DashboardView from '@/views/DashboardView.vue'
import { apiRequest } from '@/services/api'
import { useAuthStore } from '@/stores/auth'

vi.mock('@/services/api', () => ({ apiRequest: vi.fn() }))

const flock = {
  id: 'flock-1', organization_id: 'org-1', farm_id: 'farm-1', farm_name: 'Granja Horizonte',
  poultry_house_id: 'house-1', poultry_house_name: 'Aviário 1', code: '2026-001',
  production_type: 'BROILER', sex: 'MIXED', genetic_line: 'Cobb', placed_at: '2026-06-17',
  placement_time: null, hatch_date: null, expected_withdrawal_date: null,
  initial_bird_count: 30000, received_bird_count: 30000, initial_average_weight_g: '42',
  initial_feed_stock_kg: null, breeder_farm: null, breeder_flock: null, hatchery: null,
  source_location: null, transport_reference: null, driver_name: null, vehicle_description: null,
  vehicle_plate: null, transport_mortality: 0, litter_type: null, litter_condition: null,
  notes: null, status: 'ACTIVE', closed_at: null, priority_score: 100,
  priority_reasons: ['Mortalidade acima da média recente'], latest_mortality: 18,
  recent_mortality_average: '6.00',
  metrics: {
    bird_age_days: 21, transport_mortality: 0, cumulative_mortality: 180,
    cumulative_culls: 20, cumulative_losses: 200, withdrawn_birds: 0,
    estimated_live_birds: 29800, mortality_percentage: '0.60', latest_weight_g: '1036',
    latest_weight_date: '2026-07-08', accumulated_gpd_g_day: '47.33', interval_gpd_g_day: '63.00',
    feed_delivered_kg: '24000', feed_stock_kg: '1200', feed_stock_measured_at: '2026-07-08T08:00:00Z',
    feed_stock_data_quality: 'ESTIMATED', feed_stock_level_index: 2, feed_stock_fill_percentage: '25.00',
    current_feed_type: 'Crescimento', estimated_feed_consumed_kg: '22800', apparent_feed_conversion: '0.74',
    estimated_feed_days_remaining: '3.5', projected_feed_depletion_date: '2026-07-12',
    last_record_date: '2026-07-08', pending_activities: 2, overdue_activities: 1,
  },
}

describe('DashboardView field operations', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.mocked(apiRequest).mockReset()
  })

  it('shows the technician portfolio and priority reason', async () => {
    const auth = useAuthStore()
    auth.user = { id: 'tech-1', organization_id: 'org-1', team_id: 'team-1', full_name: 'Técnico Campo', email: 'technician@example.com', roles: ['TECHNICIAN'] }
    vi.mocked(apiRequest).mockResolvedValueOnce({
      role: 'TECHNICIAN',
      summary: { assigned_farms: 40, active_flocks: 40, estimated_live_birds: 1192000, missing_records: 4, overdue_activities: 2, open_occurrences: 1, cumulative_mortality: 7200, cumulative_culls: 600, low_feed_stock: 3, pending_feed_requests: 2, activities_due_today: 5 },
      oldest_flock: flock,
      youngest_flock: flock,
      heaviest_flock: flock,
      priority_flocks: [flock],
    })

    const wrapper = mount(DashboardView, { global: { stubs: { RouterLink: { template: '<a><slot /></a>' } } } })
    await flushPromises()

    expect(wrapper.text()).toContain('1.192.000')
    expect(wrapper.text()).toContain('Granjas por prioridade')
    expect(wrapper.text()).toContain('Mortalidade acima da média recente')
    expect(wrapper.text()).not.toContain('Relação água/ração')
  })
})
