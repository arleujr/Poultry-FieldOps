import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import FarmsView from '@/views/FarmsView.vue'
import { apiRequest } from '@/services/api'
import { useAuthStore } from '@/stores/auth'

vi.mock('@/services/api', () => ({ apiRequest: vi.fn() }))

describe('FarmsView', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.mocked(apiRequest).mockReset()
  })

  it('renders a flock card with operational indicators', async () => {
    const auth = useAuthStore()
    auth.user = { id: 'tech', organization_id: 'org', team_id: 'team', full_name: 'Técnico', email: 'tech@example.com', roles: ['TECHNICIAN'] }
    vi.mocked(apiRequest)
      .mockResolvedValueOnce([{ id: 'farm', name: 'Granja Boa Esperança', city: 'Ubá', state: 'MG', team_id: 'team', active_flocks: 1 }])
      .mockResolvedValueOnce([{
        id: 'flock', organization_id: 'org', farm_id: 'farm', farm_name: 'Granja Boa Esperança',
        poultry_house_id: 'house', poultry_house_name: 'Aviário 2', code: '2026-014',
        production_type: 'BROILER', sex: 'MIXED', genetic_line: 'Cobb', placed_at: '2026-06-17',
        placement_time: null, hatch_date: null, expected_withdrawal_date: null, initial_bird_count: 30000,
        received_bird_count: 30000, initial_average_weight_g: '42', initial_feed_stock_kg: null,
        breeder_farm: null, breeder_flock: null, hatchery: null, source_location: null,
        transport_reference: null, driver_name: null, vehicle_description: null, vehicle_plate: null,
        transport_mortality: 0, litter_type: null, litter_condition: null, notes: null, status: 'ACTIVE', closed_at: null,
        metrics: { bird_age_days: 21, transport_mortality: 0, cumulative_mortality: 180,
          cumulative_culls: 20, cumulative_losses: 200, withdrawn_birds: 0,
          estimated_live_birds: 29800, mortality_percentage: '0.60', latest_weight_g: '1036',
          latest_weight_date: '2026-07-08', accumulated_gpd_g_day: '47.33', interval_gpd_g_day: '63.00',
          feed_delivered_kg: '24000', feed_stock_kg: '1200', feed_stock_measured_at: '2026-07-08T08:00:00Z',
          feed_stock_data_quality: 'ESTIMATED', feed_stock_level_index: 2, feed_stock_fill_percentage: '25.00',
          current_feed_type: 'Crescimento', estimated_feed_consumed_kg: '22800', apparent_feed_conversion: '0.74',
          estimated_feed_days_remaining: null, projected_feed_depletion_date: null,
          last_record_date: '2026-07-08', pending_activities: 0, overdue_activities: 0 },
      }])

    const wrapper = mount(FarmsView, { global: { stubs: { RouterLink: { template: '<a><slot /></a>' } } } })
    await flushPromises()

    expect(wrapper.text()).toContain('Granja Boa Esperança')
    expect(wrapper.text()).toContain('29.800')
    expect(wrapper.text()).toContain('1.036 g')
    expect(wrapper.text()).toContain('Acompanhamento regular')
  })
})
