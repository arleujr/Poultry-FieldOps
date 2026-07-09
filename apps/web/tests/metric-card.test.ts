import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import MetricCard from '@/components/MetricCard.vue'

describe('MetricCard', () => {
  it('does not convert missing values into zero', () => {
    const wrapper = mount(MetricCard, { props: { label: 'Água', value: 'Sem dado' } })
    expect(wrapper.text()).toContain('Sem dado')
    expect(wrapper.text()).not.toContain('0')
  })
})
