import { expect, test } from '@playwright/test'

const user = {
  id: '00000000-0000-4000-8000-000000000101',
  organization_id: '00000000-0000-4000-8000-000000000001',
  team_id: '00000000-0000-4000-8000-000000000011',
  full_name: 'Técnico de Campo Demo',
  email: 'technician@example.com',
  roles: ['TECHNICIAN'],
}

const metrics = {
  bird_age_days: 21,
  transport_mortality: 8,
  cumulative_mortality: 168,
  cumulative_culls: 24,
  cumulative_losses: 192,
  withdrawn_birds: 0,
  estimated_live_birds: 29808,
  mortality_percentage: '0.56',
  latest_weight_g: '1036',
  latest_weight_date: '2026-07-08',
  accumulated_gpd_g_day: '47.33',
  interval_gpd_g_day: '51.40',
  feed_delivered_kg: '18000',
  feed_stock_kg: '4200',
  feed_stock_measured_at: '2026-07-08T10:00:00Z',
  feed_stock_data_quality: 'ESTIMATED',
  feed_stock_level_index: 3,
  feed_stock_fill_percentage: '37.50',
  current_feed_type: 'Ração crescimento',
  estimated_feed_consumed_kg: '13800',
  apparent_feed_conversion: '1.48',
  estimated_feed_days_remaining: '4.2',
  projected_feed_depletion_date: '2026-07-12',
  last_record_date: '2026-07-08',
  pending_activities: 2,
  overdue_activities: 0,
}

const flock = {
  id: '00000000-0000-4000-8000-000000000401',
  organization_id: user.organization_id,
  farm_id: '00000000-0000-4000-8000-000000000201',
  farm_name: 'Granja Boa Esperança',
  poultry_house_id: '00000000-0000-4000-8000-000000000301',
  poultry_house_name: 'Aviário 1',
  code: 'LOTE-2026-014',
  production_type: 'BROILER',
  status: 'ACTIVE',
  sex: 'MIXED',
  genetic_line: 'Cobb 500',
  placed_at: '2026-06-17',
  placement_time: '08:00:00',
  hatch_date: '2026-06-17',
  expected_withdrawal_date: '2026-07-29',
  initial_bird_count: 30000,
  received_bird_count: 30008,
  initial_average_weight_g: '42',
  initial_feed_stock_kg: '5000',
  breeder_farm: 'Núcleo de matrizes demonstrativo',
  breeder_flock: 'MAT-2026-04',
  hatchery: 'Incubatório demonstrativo',
  source_location: 'Minas Gerais',
  transport_reference: 'TR-2026-014',
  driver_name: null,
  vehicle_description: null,
  vehicle_plate: null,
  transport_mortality: 8,
  litter_type: 'Maravalha',
  litter_condition: 'Preparada',
  notes: null,
  closed_at: null,
  metrics,
  priority_score: 85,
  priority_reasons: ['Relato aguardando resposta do técnico'],
  latest_mortality: 18,
  recent_mortality_average: '6.00',
}

test.beforeEach(async ({ page }) => {
  await page.route('**/api/v1/**', async (route) => {
    const request = route.request()
    const url = new URL(request.url())
    const path = url.pathname + url.search

    if (path === '/api/v1/auth/login' && request.method() === 'POST') {
      await route.fulfill({
        json: {
          access_token: 'demo-access-token',
          refresh_token: 'demo-refresh-token',
          token_type: 'bearer',
          expires_in: 1800,
        },
      })
      return
    }
    if (path === '/api/v1/auth/me') {
      await route.fulfill({ json: user })
      return
    }
    if (path === '/api/v1/field/dashboard') {
      await route.fulfill({
        json: {
          role: 'TECHNICIAN',
          summary: {
            assigned_farms: 40,
            active_flocks: 58,
            estimated_live_birds: 1180000,
            missing_records: 7,
            overdue_activities: 1,
            open_occurrences: 2,
            cumulative_mortality: 6420,
            cumulative_culls: 980,
            low_feed_stock: 3,
            pending_feed_requests: 4,
            activities_due_today: 5,
          },
          oldest_flock: flock,
          youngest_flock: {
            ...flock,
            id: 'youngest',
            farm_name: 'Granja Horizonte',
            metrics: { ...metrics, bird_age_days: 4 },
          },
          heaviest_flock: flock,
          priority_flocks: [flock],
        },
      })
      return
    }
    if (path === '/api/v1/field/farms') {
      await route.fulfill({
        json: [{ id: flock.farm_id, team_id: user.team_id, name: flock.farm_name, city: 'Ubá', state: 'MG' }],
      })
      return
    }
    if (path.startsWith('/api/v1/field/flocks?')) {
      await route.fulfill({ json: [flock] })
      return
    }
    if (path === '/api/v1/notifications?unread_only=true') {
      await route.fulfill({ json: [] })
      return
    }
    if (path === '/api/v1/events/stream') {
      await route.fulfill({ status: 503, body: '' })
      return
    }
    await route.fulfill({ status: 404, json: { detail: `Unhandled test route: ${path}` } })
  })
})

test('technician signs in and reviews the operational portfolio', async ({ page }) => {
  await page.goto('/login')
  await expect(page.getByRole('heading', { name: 'Poultry FieldOps' })).toBeVisible()

  await page.getByRole('button', { name: 'Entrar' }).click()

  await expect(page.getByText('Granjas sob responsabilidade')).toBeVisible()
  await expect(page.getByText('1.180.000').first()).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Granjas por prioridade' })).toBeVisible()
  await expect(page.getByText('Relato aguardando resposta do técnico')).toBeVisible()

  await page.getByRole('link', { name: 'Granjas e lotes' }).first().click()
  await expect(page.getByRole('heading', { name: 'Granjas e lotes' })).toBeVisible()
  await expect(page.getByText('Granja Boa Esperança').first()).toBeVisible()
  await expect(page.getByText('1.036 g')).toBeVisible()
  await expect(page.getByText('4.200 kg')).toBeVisible()
})
