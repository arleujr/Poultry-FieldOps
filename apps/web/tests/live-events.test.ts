import { describe, expect, it } from 'vitest'
import { parseNotificationEventBlock } from '@/services/live-events'

describe('live event parsing', () => {
  it('accepts only valid notification counts', () => {
    expect(parseNotificationEventBlock('event: notifications\ndata: {"unread":3}')).toEqual({ unread: 3 })
    expect(parseNotificationEventBlock('event: other\ndata: {"unread":3}')).toBeNull()
    expect(parseNotificationEventBlock('event: notifications\ndata: invalid')).toBeNull()
    expect(parseNotificationEventBlock('event: notifications\ndata: {"unread":-1}')).toBeNull()
  })
})
