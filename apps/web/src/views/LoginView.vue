<script setup lang="ts">
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { appConfig } from '@/config/app'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const router = useRouter()
const route = useRoute()
const email = ref('worker@example.com')
const password = ref('FieldOpsDemo!2026')

async function submit(): Promise<void> {
  try {
    await auth.signIn(email.value, password.value)
    const redirect = typeof route.query.redirect === 'string' ? route.query.redirect : '/'
    await router.replace(redirect)
  } catch {
    // The store exposes a stable, user-facing error message.
  }
}
</script>

<template>
  <main class="login-page">
    <form class="login-card" @submit.prevent="submit">
      <div class="login-card__mark" aria-hidden="true">P</div>
      <h1>{{ appConfig.name }}</h1>
      <p>Registros, ocorrências e acompanhamento da operação de campo.</p>

      <div class="form-grid">
        <div class="field">
          <label for="email">E-mail</label>
          <input id="email" v-model.trim="email" type="email" autocomplete="username" required />
        </div>
        <div class="field">
          <label for="password">Senha</label>
          <input id="password" v-model="password" type="password" autocomplete="current-password" minlength="8" required />
        </div>
        <p v-if="auth.error" class="error-message" role="alert">{{ auth.error }}</p>
        <button class="button button--full" type="submit" :disabled="auth.loading">
          {{ auth.loading ? 'Entrando...' : 'Entrar' }}
        </button>
      </div>

      <p v-if="appConfig.demoMode" class="warning-message">
        Ambiente de demonstração com dados fictícios. As credenciais acima são exclusivas do ambiente local.
      </p>
    </form>
  </main>
</template>
