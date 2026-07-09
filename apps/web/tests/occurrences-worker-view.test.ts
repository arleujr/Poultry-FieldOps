import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import OccurrencesView from '@/views/OccurrencesView.vue'
import { apiRequest } from '@/services/api'
import { useAuthStore } from '@/stores/auth'

vi.mock('@/services/api', () => ({ apiRequest: vi.fn() }))

const farm = { id: 'farm-1', team_id: 'team-1', name: 'Granja Boa Esperança', city: 'Ubá', state: 'MG' }
const flock = {
  id: 'flock-1', farm_id: 'farm-1', poultry_house_id: 'house-1', poultry_house_name: 'Aviário 1',
  code: 'LOTE-2026-014', status: 'ACTIVE', placement_date: '2026-06-17', initial_bird_count: 30000,
}

describe('OccurrencesView for farm workers', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    const auth = useAuthStore()
    auth.user = {
      id: 'worker-1', organization_id: 'org-1', team_id: 'team-1', full_name: 'Responsável da granja',
      email: 'worker@example.com', roles: ['FARM_WORKER'],
    }
    vi.mocked(apiRequest).mockReset()
    vi.mocked(apiRequest).mockImplementation(async (path, options) => {
      if (path === '/occurrences' && options?.method === 'POST') return { id: 'occurrence-1' }
      if (path === '/occurrences') return []
      if (path === '/operations/farms') return [farm]
      if (path === '/operations/flocks') return [flock]
      throw new Error(`Unexpected request: ${path}`)
    })
  })

  it('offers four simple subjects without asking the worker for severity', async () => {
    const wrapper = mount(OccurrencesView)
    await flushPromises()

    expect(wrapper.text()).toContain('Com o que o problema está relacionado?')
    expect(wrapper.text()).toContain('Aves')
    expect(wrapper.text()).toContain('Ração')
    expect(wrapper.text()).toContain('Equipamento')
    expect(wrapper.text()).toContain('Outro')
    expect(wrapper.text()).not.toContain('Gravidade')
    expect(wrapper.text()).not.toContain('Urgência')
  })

  it('submits observed information without a worker-defined priority', async () => {
    const wrapper = mount(OccurrencesView)
    await flushPromises()

    await wrapper.find('textarea#occurrence-description').setValue('As fezes estão muito líquidas desde a manhã.')
    await wrapper.find('form.panel').trigger('submit')
    await flushPromises()

    const createCall = vi.mocked(apiRequest).mock.calls.find(
      ([path, options]) => path === '/occurrences' && options?.method === 'POST',
    )
    expect(createCall).toBeDefined()
    const body = JSON.parse(String(createCall?.[1]?.body))
    expect(body).toEqual({
      farm_id: 'farm-1',
      poultry_house_id: 'house-1',
      flock_id: 'flock-1',
      category: 'birds',
      description: 'As fezes estão muito líquidas desde a manhã.',
      source: 'APP',
    })
    expect(body).not.toHaveProperty('urgency')
    expect(body).not.toHaveProperty('severity')
  })
})
