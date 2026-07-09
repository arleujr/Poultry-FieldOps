import { apiRequest } from '@/services/api'

const SUBSCRIPTION_ID_KEY = 'fieldops.push-subscription-id'

export interface PushConfiguration {
  enabled: boolean
  public_key: string | null
}

function base64UrlToUint8Array(value: string): Uint8Array<ArrayBuffer> {
  const padding = '='.repeat((4 - (value.length % 4)) % 4)
  const base64 = (value + padding).replace(/-/g, '+').replace(/_/g, '/')
  const decoded = window.atob(base64)
  return Uint8Array.from(decoded, (character) => character.charCodeAt(0))
}

export function supportsWebPush(): boolean {
  return 'serviceWorker' in navigator && 'PushManager' in window && 'Notification' in window
}

export async function getPushConfiguration(): Promise<PushConfiguration> {
  return apiRequest<PushConfiguration>('/notifications/push-configuration')
}

async function persistSubscription(subscription: PushSubscription): Promise<string> {
  const result = await apiRequest<{ id: string; active: boolean }>('/notifications/push-subscriptions', {
    method: 'POST',
    body: JSON.stringify(subscription.toJSON()),
  })
  localStorage.setItem(SUBSCRIPTION_ID_KEY, result.id)
  return result.id
}

export async function getCurrentPushSubscription(): Promise<PushSubscription | null> {
  if (!supportsWebPush()) return null
  const registration = await navigator.serviceWorker.ready
  return registration.pushManager.getSubscription()
}

export async function enableWebPush(configuration: PushConfiguration): Promise<void> {
  if (!supportsWebPush()) throw new Error('Este navegador não oferece suporte a notificações push.')
  if (!configuration.enabled || !configuration.public_key) {
    throw new Error('As notificações push não estão configuradas neste ambiente.')
  }
  const permission = await Notification.requestPermission()
  if (permission !== 'granted') throw new Error('A permissão para notificações não foi concedida.')

  const registration = await navigator.serviceWorker.ready
  const existing = await registration.pushManager.getSubscription()
  const subscription =
    existing ??
    (await registration.pushManager.subscribe({
      userVisibleOnly: true,
      applicationServerKey: base64UrlToUint8Array(configuration.public_key),
    }))
  await persistSubscription(subscription)
}

export async function disableWebPush(): Promise<void> {
  const subscription = await getCurrentPushSubscription()
  const subscriptionId = localStorage.getItem(SUBSCRIPTION_ID_KEY)
  if (subscriptionId) {
    await apiRequest<void>(`/notifications/push-subscriptions/${subscriptionId}`, { method: 'DELETE' })
  }
  if (subscription) await subscription.unsubscribe()
  localStorage.removeItem(SUBSCRIPTION_ID_KEY)
}

export async function reconcileWebPushSubscription(): Promise<boolean> {
  const subscription = await getCurrentPushSubscription()
  if (!subscription) return false
  await persistSubscription(subscription)
  return true
}
