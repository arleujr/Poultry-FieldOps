import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import TrendBarChart from '@/components/TrendBarChart.vue'

describe('TrendBarChart', () => {
  it('distinguishes recorded zero from missing data', () => {
    const wrapper = mount(TrendBarChart, {
      props: {
        title: 'Mortalidade',
        unit: 'aves',
        points: [
          { date: '2026-07-07', value: null },
          { date: '2026-07-08', value: 0 },
        ],
      },
    })

    const points = wrapper.findAll('[role="listitem"]')
    expect(points[0]?.attributes('aria-label')).toContain('sem dado')
    expect(points[0]?.text()).toContain('—')
    expect(points[1]?.attributes('aria-label')).toContain('0 aves')
    expect(points[1]?.text()).toContain('0')
  })
})
