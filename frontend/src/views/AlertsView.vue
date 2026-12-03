<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import { api } from '../api'
import StatusBadge from '../components/StatusBadge.vue'
import { useAuthStore } from '../stores/auth'
import { useLiveStore } from '../stores/live'

const rows = ref<any[]>([])
const auth = useAuthStore()
const live = useLiveStore()
async function load() { rows.value = await api('/alerts') }
async function acknowledge(id: string, value: boolean) { await api(`/alerts/${id}/acknowledge`, { method: 'POST', csrf: auth.csrfToken, body: JSON.stringify({ acknowledged: value }) }); await load() }
onMounted(load); watch(() => live.revision, load)
</script>

<template><div class="page-wrap"><header class="page-header"><div><div class="eyebrow">ALERT CENTER</div><h1>Alerts</h1><p>Research, data, and execution incidents are recorded here. Critical alerts can also be emailed.</p></div></header><section class="panel alert-list"><div v-if="!rows.length" class="empty-state">No alerts.</div><article v-for="row in rows" :key="row.id" :class="['alert-row', row.severity]"><div class="alert-symbol">{{ row.severity === 'critical' || row.severity === 'error' ? '!' : 'i' }}</div><div><div><StatusBadge :status="row.severity" /><small>{{ row.category }} · {{ row.created_at?.slice(0, 19).replace('T', ' ') }}</small></div><h3>{{ row.title }}</h3><p>{{ row.message }}</p><small>Email:{{ row.delivered_email ? 'Sent' : 'Not sent' }}</small></div><button class="secondary-button" @click="acknowledge(row.id, !row.acknowledged)">{{ row.acknowledged ? 'Mark unacknowledged' : 'Acknowledge' }}</button></article></section></div></template>
