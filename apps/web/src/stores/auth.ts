import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import { apiRequest, clearTokens, login as loginRequest, storeTokens } from '@/services/api'
import type { UserProfile } from '@/types/api'

export const useAuthStore = defineStore('auth', () => {
  const user = ref<UserProfile | null>(null)
  const loading = ref(false)
  const error = ref<string | null>(null)

  const isAuthenticated = computed(() => user.value !== null)
  const primaryRole = computed(() => user.value?.roles[0] ?? null)

  async function signIn(email: string, password: string): Promise<void> {
    loading.value = true
    error.value = null
    try {
      storeTokens(await loginRequest(email, password))
      user.value = await apiRequest<UserProfile>('/auth/me')
    } catch (caught) {
      clearTokens()
      error.value = caught instanceof Error ? caught.message : 'Não foi possível entrar.'
      throw caught
    } finally {
      loading.value = false
    }
  }

  async function restore(): Promise<void> {
    if (user.value) return
    try {
      user.value = await apiRequest<UserProfile>('/auth/me')
    } catch {
      clearTokens()
      user.value = null
    }
  }

  async function signOut(): Promise<void> {
    try {
      await apiRequest<void>('/auth/logout', { method: 'POST' })
    } finally {
      clearTokens()
      user.value = null
    }
  }

  function hasRole(...roles: UserProfile['roles']): boolean {
    return roles.some((role) => user.value?.roles.includes(role))
  }

  return { user, loading, error, isAuthenticated, primaryRole, signIn, restore, signOut, hasRole }
})
