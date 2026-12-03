<script setup lang="ts">
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'

const username = ref('admin')
const password = ref('admin')
const error = ref('')
const loading = ref(false)
const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

async function submit() {
  loading.value = true
  error.value = ''
  try {
    await auth.login(username.value, password.value)
    await router.push(typeof route.query.next === 'string' ? route.query.next : '/')
  } catch (reason: any) {
    error.value = reason.message || 'Sign-in failed'
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="login-page">
    <section class="login-story">
      <div class="eyebrow">QUANTITATIVE RESEARCH CONTROL PLANE</div>
      <h1>Save verifiable evidence<br />for every strategy.</h1>
      <p>Research, forward observation, paper execution, and risk authorization share one audit trail.</p>
      <div class="signal-lines"><i /><i /><i /><i /><i /></div>
    </section>
    <section class="login-panel">
      <form class="login-card" @submit.prevent="submit">
        <span class="brand-mark large">DS</span>
        <h2>Sign in to Deepstock</h2>
        <p>Strategy research library and automated trading console</p>
        <label>Username<input v-model="username" autocomplete="username" /></label>
        <label>Password<input v-model="password" type="password" autocomplete="current-password" /></label>
        <div v-if="error" class="form-error">{{ error }}</div>
        <button class="primary-button" :disabled="loading">{{ loading ? 'Verifying…' : 'Sign in' }}</button>
        <small>Sessions use secure HttpOnly cookies. Every write requires CSRF validation.</small>
      </form>
    </section>
  </div>
</template>
