<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import { api } from '../api'
import StatusBadge from '../components/StatusBadge.vue'
import { useAuthStore } from '../stores/auth'
import { useLiveStore } from '../stores/live'
import { useDisplay } from '../i18n'

const { t, timestamp, errorText } = useDisplay()

const rows = ref<any[]>([])
const error = ref<unknown>(null)
const auth = useAuthStore()
const live = useLiveStore()
async function load() {
  try { rows.value = await api('/alerts'); error.value = null }
  catch (reason) { error.value = reason }
}
async function acknowledge(id: string, value: boolean) {
  try {
    await api(`/alerts/${id}/acknowledge`, { method: 'POST', csrf: auth.csrfToken, body: JSON.stringify({ acknowledged: value }) })
    await load()
  } catch (reason) { error.value = reason }
}
onMounted(load); watch(() => live.revision, load)
</script>

<template><div class="page-wrap"><header class="page-header"><div><div class="eyebrow">{{ t('copy.alertCenter') }}</div><h1>{{ t('copy.alerts') }}</h1><p>{{ t('copy.alertsIntro') }}</p></div></header><div v-if="error" class="form-error" role="alert">{{ errorText(error) }}</div><section class="panel alert-list"><div v-if="!rows.length" class="empty-state">{{ t('copy.noAlerts') }}</div><article v-for="row in rows" :key="row.id" :class="['alert-row', row.severity]"><div class="alert-symbol">{{ row.severity === 'critical' || row.severity === 'error' ? '!' : 'i' }}</div><div><div><StatusBadge :status="row.severity" /><small>{{ row.category }} · {{ timestamp(row.created_at) }}</small></div><h3>{{ row.title }}</h3><p>{{ row.message }}</p><small>{{ t('copy.emailSentFlag', { status: t(row.delivered_email ? 'copy.sent' : 'copy.notSent') }) }}</small></div><button class="secondary-button" @click="acknowledge(row.id, !row.acknowledged)">{{ t(row.acknowledged ? 'copy.markUnacknowledged' : 'copy.acknowledge') }}</button></article></section></div></template>
