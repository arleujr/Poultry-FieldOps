import { createApp } from 'vue'
import { createPinia } from 'pinia'
import { createI18n } from 'vue-i18n'
import { registerSW } from 'virtual:pwa-register'
import App from '@/App.vue'
import router from '@/router'
import messages from '@/locales/pt-BR.json'
import '@/style.css'

const i18n = createI18n({ legacy: false, locale: 'pt-BR', fallbackLocale: 'pt-BR', messages: { 'pt-BR': messages } })
registerSW({ immediate: true })

createApp(App).use(createPinia()).use(router).use(i18n).mount('#app')
