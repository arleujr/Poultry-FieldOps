<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import StatusBanner from '@/components/StatusBanner.vue'
import { appConfig } from '@/config/app'
import { connectLiveEvents, type LiveEventConnection, type NotificationEventPayload } from '@/services/live-events'
import { apiRequest } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import type { NotificationItem } from '@/types/api'

const auth = useAuthStore()
const router = useRouter()
const menuOpen = ref(false)
const unreadNotifications = ref(0)
let liveConnection: LiveEventConnection | null = null
let pollingTimer: number | null = null

const links = computed(() => {
  if (auth.hasRole('FARM_WORKER')) {
    return [
      { to: '/', label: 'Meu lote', icon: '⌂', visible: true },
      { to: '/daily-record', label: 'Registro de hoje', icon: '＋', visible: true },
      { to: '/weighing', label: 'Pesagem', icon: '⚖', visible: true },
      { to: '/feed', label: 'Ração', icon: '◫', visible: true },
      { to: '/occurrences', label: 'Informar problema', icon: '!', visible: true },
      { to: '/agenda', label: 'Minhas atividades', icon: '◷', visible: true },
      { to: '/notifications', label: unreadNotifications.value > 0 ? `Avisos (${unreadNotifications.value})` : 'Avisos', icon: '●', visible: true },
    ]
  }
  if (auth.hasRole('TECHNICIAN')) {
    return [
      { to: '/', label: 'Central de campo', icon: '⌂', visible: true },
      { to: '/farms', label: 'Minhas granjas', icon: '▤', visible: true },
      { to: '/agenda', label: 'Agenda', icon: '◷', visible: true },
      { to: '/feed', label: 'Ração', icon: '◫', visible: true },
      { to: '/occurrences', label: 'Ocorrências', icon: '!', visible: true },
      { to: '/notifications', label: unreadNotifications.value > 0 ? `Avisos (${unreadNotifications.value})` : 'Avisos', icon: '●', visible: true },
      { to: '/alerts', label: 'Alertas', icon: '▲', visible: true },
    ]
  }
  if (auth.hasRole('MANAGER')) {
    return [
      { to: '/', label: 'Visão da equipe', icon: '⌂', visible: true },
      { to: '/farms', label: 'Granjas', icon: '▤', visible: true },
      { to: '/agenda', label: 'Agenda da equipe', icon: '◷', visible: true },
      { to: '/feed', label: 'Ração', icon: '◫', visible: true },
      { to: '/occurrences', label: 'Ocorrências', icon: '!', visible: true },
      { to: '/notifications', label: unreadNotifications.value > 0 ? `Avisos (${unreadNotifications.value})` : 'Avisos', icon: '●', visible: true },
    ]
  }
  return [
    { to: '/', label: 'Início', icon: '⌂', visible: true },
    { to: '/farms', label: 'Granjas e lotes', icon: '▤', visible: true },
    { to: '/agenda', label: 'Agenda', icon: '◷', visible: true },
    { to: '/feed', label: 'Ração', icon: '◫', visible: true },
    { to: '/occurrences', label: 'Ocorrências', icon: '!', visible: true },
    { to: '/admin', label: 'Administração', icon: '⚙', visible: true },
  ]
})



async function refreshUnreadNotifications(): Promise<void> {
  try {
    const rows = await apiRequest<NotificationItem[]>('/notifications?unread_only=true')
    unreadNotifications.value = rows.length
  } catch {
    // The normal polling cycle will retry without interrupting the active workflow.
  }
}

function handleNotificationEvent(event: Event): void {
  const payload = (event as CustomEvent<NotificationEventPayload>).detail
  unreadNotifications.value = payload.unread
}

onMounted(() => {
  window.addEventListener('fieldops:notifications', handleNotificationEvent)
  liveConnection = connectLiveEvents()
  void refreshUnreadNotifications()
  pollingTimer = window.setInterval(() => void refreshUnreadNotifications(), 60_000)
})

onUnmounted(() => {
  window.removeEventListener('fieldops:notifications', handleNotificationEvent)
  liveConnection?.stop()
  if (pollingTimer !== null) window.clearInterval(pollingTimer)
})

async function logout(): Promise<void> {
  await auth.signOut()
  await router.push('/login')
}
</script>

<template>
  <div class="app-shell">
    <header class="topbar">
      <RouterLink class="brand" to="/" aria-label="Página inicial">
        <span class="brand__mark" aria-hidden="true">P</span>
        <span>{{ appConfig.name }}</span>
      </RouterLink>
      <button class="menu-button" type="button" :aria-expanded="menuOpen" aria-controls="mobile-menu" @click="menuOpen = !menuOpen">
        <span aria-hidden="true">☰</span><span class="sr-only">Abrir menu</span>
      </button>
      <div class="topbar__user">
        <span>{{ auth.user?.full_name }}</span>
        <button type="button" class="text-button" @click="logout">Sair</button>
      </div>
    </header>

    <StatusBanner />

    <aside id="mobile-menu" class="sidebar" :class="{ 'sidebar--open': menuOpen }">
      <nav aria-label="Navegação principal">
        <RouterLink v-for="link in links.filter((item) => item.visible)" :key="link.to" :to="link.to" class="nav-link" @click="menuOpen = false">
          <span class="nav-link__icon" aria-hidden="true">{{ link.icon }}</span>
          <span>{{ link.label }}</span>
        </RouterLink>
      </nav>
      <p class="sidebar__role">Perfil: {{ auth.primaryRole }}</p>
    </aside>

    <main id="main-content" class="main-content" tabindex="-1">
      <RouterView />
    </main>

    <nav class="bottom-nav" aria-label="Navegação rápida">
      <RouterLink v-for="link in links.filter((item) => item.visible).slice(0, 5)" :key="link.to" :to="link.to" class="bottom-nav__link">
        <span aria-hidden="true">{{ link.icon }}</span>
        <span>{{ link.label }}</span>
      </RouterLink>
    </nav>
  </div>
</template>
