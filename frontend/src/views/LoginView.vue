<script setup lang="ts">
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'
import LanguageSelect from '../components/LanguageSelect.vue'
import { useDisplay } from '../i18n'

const { t, errorText } = useDisplay()

const username = ref('admin')
const password = ref('admin')
const error = ref<unknown>(null)
const loading = ref(false)
const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

async function submit() {
  loading.value = true
  error.value = null
  try {
    await auth.login(username.value, password.value)
    await router.push(typeof route.query.next === 'string' ? route.query.next : '/')
  } catch (reason) {
    error.value = reason
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="login-page">
    <section class="login-story">
      <div class="eyebrow">{{ t('copy.researchControl') }}</div>
      <h1>{{ t('copy.loginHeadline') }}</h1>
      <p>{{ t('copy.loginIntro') }}</p>
      <div class="signal-lines"><i /><i /><i /><i /><i /></div>
    </section>
    <section class="login-panel">
      <form class="login-card" @submit.prevent="submit">
        <span class="brand-mark large">DS</span>
        <LanguageSelect />
        <h2>{{ t('copy.loginTitle') }}</h2>
        <p>{{ t('copy.loginSubtitle') }}</p>
        <label>{{ t('copy.username') }}<input v-model="username" autocomplete="username" /></label>
        <label>{{ t('copy.password') }}<input v-model="password" type="password" autocomplete="current-password" /></label>
        <div v-if="error" class="form-error" role="alert">{{ errorText(error, true) }}</div>
        <button class="primary-button" :disabled="loading">{{ t(loading ? 'copy.verifying' : 'copy.signIn') }}</button>
        <small>{{ t('copy.sessionSecurity') }}</small>
      </form>
    </section>
  </div>
</template>
