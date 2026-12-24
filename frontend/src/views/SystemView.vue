<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import { api } from '../api'
import StatusBadge from '../components/StatusBadge.vue'
import OperationsOverview from '../components/OperationsOverview.vue'
import { useAuthStore } from '../stores/auth'
import { useLiveStore } from '../stores/live'
import { useDisplay } from '../i18n'

const { t, date, timestamp, errorText } = useDisplay()

const dashboard = ref<any>(null)
const liveData = ref<any>(null)
const notes = ref<any[]>([])
const currentPassword = ref('')
const newPassword = ref('')
const message = ref('')
const error = ref<unknown>(null)
const auth = useAuthStore()
const live = useLiveStore()
async function load() {
  try {
    const [dashboardResult, liveResult, noteResult] = await Promise.all([
      api<any>('/dashboard'),
      api<any>('/live/overview'),
      api<any[]>('/notes'),
    ])
    dashboard.value = dashboardResult
    liveData.value = liveResult
    notes.value = noteResult
    error.value = null
  } catch (reason) { error.value = reason }
}
async function changePassword() { try { await api('/auth/change-password', { method: 'POST', csrf: auth.csrfToken, body: JSON.stringify({ current_password: currentPassword.value, new_password: newPassword.value }) }); auth.user = null; location.href = `${import.meta.env.BASE_URL}login` } catch (reason) { error.value = reason } }
async function testEmail() { try { error.value = null; const result: any = await api('/execution/test-email', { method: 'POST', csrf: auth.csrfToken }); message.value = result.delivered ? 'copy.testEmailSent' : 'copy.testEmailUnconfirmed'; await load() } catch (reason) { error.value = reason } }
onMounted(load); watch(() => live.revision, load)
</script>

<template><div class="page-wrap"><header class="page-header"><div><div class="eyebrow">{{ t('copy.systemGovernance') }}</div><h1>{{ t('copy.systemStatus') }}</h1><p>{{ t('copy.systemIntro') }}</p></div></header><div v-if="error" class="form-error" role="alert">{{ errorText(error) }}</div><div v-if="message" class="form-success">{{ t(message) }}</div>
  <OperationsOverview />
  <section class="detail-grid"><article class="panel"><div class="section-title"><div><small>{{ t('copy.jobsCaption') }}</small><h2>{{ t('copy.scheduledJobs') }}</h2></div></div><div class="system-row" v-for="row in dashboard?.jobs" :key="row.id"><StatusBadge :status="row.status" /><div><strong>{{ row.display_name }}</strong><small>{{ row.message }}</small></div><time>{{ timestamp(row.last_finished_at) }}</time></div></article><article class="panel"><div class="section-title"><div><small>{{ t('copy.sourcesCaption') }}</small><h2>{{ t('copy.dataSources') }}</h2></div></div><div class="system-row" v-for="row in liveData?.data_sources" :key="row.id"><StatusBadge :status="row.status" /><div><strong>{{ row.provider }}</strong><small>{{ row.node }} · {{ t('copy.sourceDate', { date: date(row.data_date) }) }}</small></div><time>{{ timestamp(row.checked_at) }}</time></div></article></section>
  <section class="panel"><div class="section-title"><div><small>{{ t('copy.noteGovernance') }}</small><h2>{{ t('copy.noteReview') }}</h2></div><span>{{ t('copy.chatDecision') }}</span></div><div v-if="!notes.length" class="empty-state">{{ t('copy.noNotes') }}</div><div class="note-review" v-for="note in notes" :key="note.id"><div><p>{{ note.original_text }}</p><small>{{ date(note.received_at) }} · {{ note.scope_type }}<template v-if="note.strategy_id"> · {{ note.strategy_id }}</template></small></div><div><StatusBadge :status="note.status" /><span>{{ t('copy.recommendation', { value: note.recommendation ?? '—' }) }}</span><span>{{ t('copy.decision', { value: note.user_decision ?? '—' }) }}</span></div></div></section>
  <section class="detail-grid"><article class="panel"><div class="section-title"><div><small>{{ t('copy.alertChannel') }}</small><h2>{{ t('copy.emailNotifications') }}</h2></div></div><p>{{ t('copy.emailIntro') }}</p><button class="secondary-button" @click="testEmail">{{ t('copy.sendTestEmail') }}</button></article><article class="panel"><div class="section-title"><div><small>{{ t('copy.security') }}</small><h2>{{ t('copy.changePassword') }}</h2></div></div><label>{{ t('copy.currentPassword') }}<input v-model="currentPassword" type="password" /></label><label>{{ t('copy.newPassword') }}<input v-model="newPassword" type="password" minlength="8" /></label><button class="primary-button" @click="changePassword">{{ t('copy.relogin') }}</button></article></section>
  </div></template>
