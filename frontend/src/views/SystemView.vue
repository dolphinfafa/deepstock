<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import { api } from '../api'
import StatusBadge from '../components/StatusBadge.vue'
import { useAuthStore } from '../stores/auth'
import { useLiveStore } from '../stores/live'

const dashboard = ref<any>(null)
const liveData = ref<any>(null)
const notes = ref<any[]>([])
const currentPassword = ref('')
const newPassword = ref('')
const message = ref('')
const error = ref('')
const auth = useAuthStore()
const live = useLiveStore()
async function load() {
  const [dashboardResult, liveResult, noteResult] = await Promise.all([
    api<any>('/dashboard'),
    api<any>('/live/overview'),
    api<any[]>('/notes'),
  ])
  dashboard.value = dashboardResult
  liveData.value = liveResult
  notes.value = noteResult
}
async function changePassword() { try { await api('/auth/change-password', { method: 'POST', csrf: auth.csrfToken, body: JSON.stringify({ current_password: currentPassword.value, new_password: newPassword.value }) }); auth.user = null; location.href = `${import.meta.env.BASE_URL}login` } catch (reason: any) { error.value = reason.message } }
async function testEmail() { try { error.value = ''; const result: any = await api('/execution/test-email', { method: 'POST', csrf: auth.csrfToken }); message.value = result.delivered ? 'The test email was sent.' : 'Test email delivery is unconfirmed.'; await load() } catch (reason: any) { error.value = reason.message } }
onMounted(load); watch(() => live.revision, load)
</script>

<template><div class="page-wrap"><header class="page-header"><div><div class="eyebrow">SYSTEM & GOVERNANCE</div><h1>System Status</h1><p>Data sources, scheduled jobs, note governance, and security settings.</p></div></header><div v-if="error" class="form-error">{{ error }}</div><div v-if="message" class="form-success">{{ message }}</div>
  <section class="detail-grid"><article class="panel"><div class="section-title"><div><small>JOBS</small><h2>Scheduled jobs</h2></div></div><div class="system-row" v-for="row in dashboard?.jobs" :key="row.id"><StatusBadge :status="row.status" /><div><strong>{{ row.display_name }}</strong><small>{{ row.message }}</small></div><time>{{ row.last_finished_at?.slice(0, 19).replace('T', ' ') }}</time></div></article><article class="panel"><div class="section-title"><div><small>DATA SOURCES</small><h2>Data sources</h2></div></div><div class="system-row" v-for="row in liveData?.data_sources" :key="row.id"><StatusBadge :status="row.status" /><div><strong>{{ row.provider }}</strong><small>{{ row.node }} · Data date {{ row.data_date || '—' }}</small></div><time>{{ row.checked_at?.slice(0, 19).replace('T', ' ') }}</time></div></article></section>
  <section class="panel"><div class="section-title"><div><small>NOTE GOVERNANCE</small><h2>Research note review</h2></div><span>Read-only here. Record decisions in chat.</span></div><div v-if="!notes.length" class="empty-state">No notes registered. New user notes are evaluated before an explicit decision.</div><div class="note-review" v-for="note in notes" :key="note.id"><div><p>{{ note.original_text }}</p><small>{{ note.received_at?.slice(0, 10) }} · {{ note.scope_type }}<template v-if="note.strategy_id"> · {{ note.strategy_id }}</template></small></div><div><StatusBadge :status="note.status" /><span>Recommendation:{{ note.recommendation }}</span><span>Decision:{{ note.user_decision }}</span></div></div></section>
  <section class="detail-grid"><article class="panel"><div class="section-title"><div><small>ALERT CHANNEL</small><h2>Email notifications</h2></div></div><p>Email alerts cover critical execution and system events. The test must succeed before enabling live trading.</p><button class="secondary-button" @click="testEmail">Send test email</button></article><article class="panel"><div class="section-title"><div><small>SECURITY</small><h2>Change password</h2></div></div><label>Current password<input v-model="currentPassword" type="password" /></label><label>New password<input v-model="newPassword" type="password" minlength="8" /></label><button class="primary-button" @click="changePassword">Change and sign in again</button></article></section>
  </div></template>
