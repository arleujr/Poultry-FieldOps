export const appConfig = {
  name: import.meta.env.VITE_APP_NAME || 'Poultry FieldOps',
  apiBaseUrl: (import.meta.env.VITE_API_BASE_URL || '/api/v1').replace(/\/$/, ''),
  eventStreamUrl: import.meta.env.VITE_EVENT_STREAM_URL || '/api/v1/events/stream',
  locale: 'pt-BR',
  demoMode: import.meta.env.VITE_DEMO_MODE === 'true',
} as const
