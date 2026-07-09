import { appConfig } from '@/config/app'
import { getAccessToken, refreshSession } from '@/services/api'

export interface NotificationEventPayload {
  unread: number
}

export interface LiveEventConnection {
  stop: () => void
}

function dispatchNotificationEvent(payload: NotificationEventPayload): void {
  window.dispatchEvent(new CustomEvent<NotificationEventPayload>('fieldops:notifications', { detail: payload }))
}

export function parseNotificationEventBlock(block: string): NotificationEventPayload | null {
  let eventName = 'message'
  const dataLines: string[] = []
  for (const rawLine of block.split('\n')) {
    const line = rawLine.trimEnd()
    if (line.startsWith('event:')) eventName = line.slice(6).trim()
    if (line.startsWith('data:')) dataLines.push(line.slice(5).trimStart())
  }
  if (eventName !== 'notifications' || dataLines.length === 0) return null
  try {
    const value = JSON.parse(dataLines.join('\n')) as Partial<NotificationEventPayload>
    if (typeof value.unread === 'number' && value.unread >= 0) return { unread: value.unread }
  } catch {
    return null
  }
  return null
}

async function consumeStream(response: Response, signal: AbortSignal): Promise<void> {
  if (!response.body) throw new Error('Streaming response is not available.')
  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  while (!signal.aborted) {
    const { value, done } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, '\n')
    let boundary = buffer.indexOf('\n\n')
    while (boundary >= 0) {
      const payload = parseNotificationEventBlock(buffer.slice(0, boundary))
      if (payload) dispatchNotificationEvent(payload)
      buffer = buffer.slice(boundary + 2)
      boundary = buffer.indexOf('\n\n')
    }
  }
}

function resolveStreamUrl(): string {
  return new URL(appConfig.eventStreamUrl, window.location.origin).toString()
}

export function connectLiveEvents(): LiveEventConnection {
  const controller = new AbortController()
  let reconnectDelay = 1_000

  async function connect(): Promise<void> {
    while (!controller.signal.aborted) {
      const token = getAccessToken()
      if (!token) return
      try {
        let response = await fetch(resolveStreamUrl(), {
          headers: { Authorization: `Bearer ${token}`, Accept: 'text/event-stream' },
          signal: controller.signal,
        })
        if (response.status === 401 && (await refreshSession())) {
          const refreshedToken = getAccessToken()
          if (!refreshedToken) return
          response = await fetch(resolveStreamUrl(), {
            headers: { Authorization: `Bearer ${refreshedToken}`, Accept: 'text/event-stream' },
            signal: controller.signal,
          })
        }
        if (!response.ok) throw new Error(`Live connection failed with status ${response.status}.`)
        reconnectDelay = 1_000
        await consumeStream(response, controller.signal)
      } catch (error) {
        if (controller.signal.aborted) return
        console.warn('Live updates unavailable; polling remains active.', error)
      }
      await new Promise<void>((resolve) => {
        const timeout = window.setTimeout(resolve, reconnectDelay)
        controller.signal.addEventListener(
          'abort',
          () => {
            window.clearTimeout(timeout)
            resolve()
          },
          { once: true },
        )
      })
      reconnectDelay = Math.min(reconnectDelay * 2, 30_000)
    }
  }

  void connect()
  return { stop: () => controller.abort() }
}
