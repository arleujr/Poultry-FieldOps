import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import AgendaView from '@/views/AgendaView.vue'
import { apiRequest } from '@/services/api'

vi.mock('@/services/api', () => ({ apiRequest: vi.fn() }))

const response = {
  period: { start_date: '2026-07-01', end_date: '2026-07-23', timezone: 'America/Sao_Paulo' },
  summary: { total: 2, overdue: 1, due_today: 1, urgent: 1, completed: 0 },
  items: [
    {
      id: 'activity-1', farm_id: 'farm-1', farm_name: 'Granja Boa Esperança',
      poultry_house_name: 'Aviário 2', flock_id: 'flock-1', flock_code: '2026-014',
      activity_type: 'NECROPSY', title: 'Avaliação técnica do lote',
      description: 'Acompanhar o lote aos sete dias.', due_at: '2026-07-08T12:00:00Z',
      due_local: '2026-07-08T09:00:00-03:00', assigned_to: 'tech-1',
      assigned_to_name: 'Técnico Campo', status: 'PENDING', priority: 'URGENT',
      execution_role: 'TECHNICIAN', all_day: true, overdue: true, completion_notes: null,
      can_complete: true, can_manage: true,
    },
    {
      id: 'activity-2', farm_id: 'farm-2', farm_name: 'Granja Horizonte',
      poultry_house_name: 'Aviário 1', flock_id: 'flock-2', flock_code: '2026-015',
      activity_type: 'WEIGHING', title: 'Pesagem de 14 dias', description: null,
      due_at: '2026-07-09T12:00:00Z', due_local: '2026-07-09T09:00:00-03:00',
      assigned_to: 'worker-1', assigned_to_name: 'Responsável da granja', status: 'IN_PROGRESS',
      priority: 'NORMAL', execution_role: 'FARM_WORKER', all_day: true, overdue: false,
      completion_notes: null, can_complete: false, can_manage: true,
    },
  ],
}

describe('AgendaView', () => {
  beforeEach(() => {
    vi.mocked(apiRequest).mockReset()
  })

  it('renders operational priorities and assigned farms', async () => {
    vi.mocked(apiRequest).mockResolvedValueOnce(response)
    const wrapper = mount(AgendaView, {
      global: { stubs: { RouterLink: { template: '<a><slot /></a>' } } },
    })
    await flushPromises()

    expect(wrapper.text()).toContain('Agenda operacional')
    expect(wrapper.text()).toContain('Granja Boa Esperança')
    expect(wrapper.text()).toContain('Avaliação técnica do lote')
    expect(wrapper.text()).toContain('Prazo vencido')
    expect(wrapper.text()).toContain('Técnico Campo')
    expect(wrapper.text()).toContain('Urgentes')
    expect(wrapper.text()).toContain('Aguardando registro do granjeiro')
  })

  it('submits a traceable completion reason', async () => {
    vi.mocked(apiRequest)
      .mockResolvedValueOnce(response)
      .mockResolvedValueOnce({ id: 'activity-1', status: 'COMPLETED' })
      .mockResolvedValueOnce({ ...response, summary: { ...response.summary, total: 1, overdue: 0, urgent: 0 }, items: [response.items[1]] })

    const wrapper = mount(AgendaView, {
      global: { stubs: { RouterLink: { template: '<a><slot /></a>' } } },
    })
    await flushPromises()

    const completeButton = wrapper.findAll('button').find((button) => button.text() === 'Registrar conclusão')
    expect(completeButton).toBeDefined()
    await completeButton!.trigger('click')
    await wrapper.find('textarea[id="reason-activity-1"]').setValue('Avaliação realizada no horário previsto.')
    await wrapper.find('textarea[id="notes-activity-1"]').setValue('Achados registrados no lote.')
    await wrapper.find('form.agenda-action-form').trigger('submit')
    await flushPromises()

    expect(apiRequest).toHaveBeenCalledWith('/agenda/activities/activity-1', {
      method: 'PATCH',
      body: JSON.stringify({
        status: 'COMPLETED',
        reason: 'Avaliação realizada no horário previsto.',
        completion_notes: 'Achados registrados no lote.',
      }),
    })
    expect(wrapper.text()).toContain('Atividade concluída.')
  })
})
