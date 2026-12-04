import { createApp, watchEffect } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import router from './router'
import { i18n } from './i18n'
import './styles.css'

createApp(App).use(createPinia()).use(i18n).use(router).mount('#app')

watchEffect(() => {
  document.documentElement.lang = i18n.global.locale.value
  const routeName = router.currentRoute.value.name
  const key = typeof routeName === 'string' ? routeName : 'library'
  document.title = `Deepstock · ${i18n.global.t(`pages.${key}`)}`
})
