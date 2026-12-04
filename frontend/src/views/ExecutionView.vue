<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import { api } from '../api'
import StatusBadge from '../components/StatusBadge.vue'
import { useAuthStore } from '../stores/auth'
import { useLiveStore } from '../stores/live'
import { useDisplay } from '../i18n'

const { t, date, label, number, timestamp, errorText } = useDisplay()

const data = ref<any>(null)
const error = ref<unknown>(null)
const message = ref('')
const password = ref('')
const confirmation = ref('')
const auth = useAuthStore()
const live = useLiveStore()

async function load() { try { data.value = await api('/live/overview'); error.value = null } catch (reason) { error.value = reason } }
async function setKillSwitch(enabled: boolean) {
  error.value = null; message.value = ''
  try {
    await api('/execution/settings', { method: 'POST', csrf: auth.csrfToken, body: JSON.stringify({ password: password.value, global_kill_switch: enabled, confirmation: confirmation.value }) })
    message.value = enabled ? 'copy.switchLockedSuccess' : 'copy.switchUnlockedSuccess'
    password.value = ''; confirmation.value = ''; await load()
  } catch (reason) { error.value = reason }
}
async function enableLive(enabled: boolean) {
  error.value = null; message.value = ''
  try {
    await api('/execution/settings', { method: 'POST', csrf: auth.csrfToken, body: JSON.stringify({ password: password.value, live_trading_enabled: enabled, confirmation: confirmation.value }) })
    message.value = enabled ? 'copy.liveEnabledSuccess' : 'copy.liveDisabledSuccess'
    password.value = ''; confirmation.value = ''; await load()
  } catch (reason) { error.value = reason }
}
onMounted(load)
watch(() => live.revision, load)
</script>

<template>
  <div class="page-wrap"><header class="page-header"><div><div class="eyebrow">{{ t('copy.executionControl') }}</div><h1>{{ t('copy.executionCenter') }}</h1><p>{{ t('copy.executionIntro') }}</p></div></header>
    <div v-if="error" class="form-error" role="alert">{{ errorText(error) }}</div><div v-if="message" class="form-success">{{ t(message) }}</div>
    <section v-if="data" class="risk-banner" :class="{ unlocked: !data.settings.global_kill_switch }"><div><small>{{ t('copy.liveGate') }}</small><strong>{{ t(data.settings.global_kill_switch ? 'copy.switchLocked' : 'copy.switchUnlocked') }}</strong></div><div><span>{{ t('copy.globalLimit') }}</span><strong>${{ number(data.settings.live_notional_cap_usd, { maximumFractionDigits: 10 }) }}</strong></div><div><span>{{ t('copy.emailNotifications') }}</span><strong>{{ t(data.settings.email_test_passed ? 'copy.verified' : 'copy.unverified') }}</strong></div><div><span>{{ t('copy.liveInfrastructure') }}</span><strong>{{ t(data.settings.live_trading_enabled ? 'copy.enabled' : 'copy.disabled') }}</strong></div></section>
    <section v-if="data" class="detail-grid"><article class="panel"><div class="section-title"><div><small>{{ t('copy.account') }}</small><h2>{{ t('copy.accountSnapshot') }}</h2></div><StatusBadge v-if="data.account" :status="data.account.mode" /></div><div v-if="data.account" class="account-grid"><div><span>{{ t('copy.netLiquidation') }}</span><strong>{{ data.account.currency }} {{ number(data.account.net_liquidation, { maximumFractionDigits: 3 }) }}</strong></div><div><span>{{ t('copy.cash') }}</span><strong>{{ number(data.account.cash, { maximumFractionDigits: 3 }) }}</strong></div><div><span>{{ t('copy.buyingPower') }}</span><strong>{{ number(data.account.buying_power, { maximumFractionDigits: 3 }) }}</strong></div><small>{{ timestamp(data.account.captured_at) }}</small></div><div v-else class="empty-state">{{ t('copy.noAccount') }}</div></article>
      <article class="panel danger-panel"><div class="section-title"><div><small>{{ t('copy.riskControls') }}</small><h2>{{ t('copy.liveControls') }}</h2></div></div><p>{{ t('copy.liveControlsIntro') }}</p><label>{{ t('copy.adminPassword') }}<input v-model="password" type="password" /></label><label>{{ t('copy.confirmationPhrase') }}<input v-model="confirmation" placeholder="ENABLE LIVE TRADING 1000.00" /></label><div class="button-row"><button class="danger-button" @click="setKillSwitch(true)">{{ t('copy.lockSwitch') }}</button><button class="secondary-button" @click="setKillSwitch(false)">{{ t('copy.unlockSwitch') }}</button><button class="secondary-button" @click="enableLive(false)">{{ t('copy.disableLive') }}</button><button class="primary-button" @click="enableLive(true)">{{ t('copy.enableLive') }}</button></div></article></section>
    <section v-if="data" class="panel"><div class="section-title"><div><small>{{ t('copy.positionsCaption') }}</small><h2>{{ t('copy.positions') }}</h2></div></div><div class="table-wrap"><table><thead><tr><th>{{ t('copy.symbol') }}</th><th>{{ t('copy.quantity') }}</th><th>{{ t('copy.marketPrice') }}</th><th>{{ t('copy.marketValue') }}</th><th>{{ t('copy.averageCost') }}</th></tr></thead><tbody><tr v-for="row in data.positions" :key="row.symbol"><td><strong>{{ row.symbol }}</strong></td><td>{{ number(row.quantity, { maximumFractionDigits: 10 }) }}</td><td>{{ number(row.market_price, { maximumFractionDigits: 10 }) }}</td><td>{{ number(row.market_value, { maximumFractionDigits: 10 }) }}</td><td>{{ number(row.average_cost, { maximumFractionDigits: 10 }) }}</td></tr><tr v-if="!data.positions.length"><td colspan="5" class="empty-state">{{ t('copy.noPositions') }}</td></tr></tbody></table></div></section>
    <section v-if="data" class="panel"><div class="section-title"><div><small>{{ t('copy.orders') }}</small><h2>{{ t('copy.recentOrders') }}</h2></div></div><div class="table-wrap"><table><thead><tr><th>{{ t('copy.updated') }}</th><th>{{ t('copy.symbol') }}</th><th>{{ t('copy.side') }}</th><th>{{ t('copy.quantity') }}</th><th>{{ t('copy.limitPrice') }}</th><th>{{ t('copy.status') }}</th></tr></thead><tbody><tr v-for="row in data.orders" :key="row.id"><td>{{ timestamp(row.updated_at) }}</td><td>{{ row.symbol }}</td><td>{{ label('side', row.action) }}</td><td>{{ number(row.quantity, { maximumFractionDigits: 10 }) }}</td><td>{{ number(row.limit_price, { maximumFractionDigits: 10 }) }}</td><td><StatusBadge :status="row.status" /></td></tr><tr v-if="!data.orders.length"><td colspan="6" class="empty-state">{{ t('copy.noOrders') }}</td></tr></tbody></table></div></section>
    <section v-if="data" class="panel"><div class="section-title"><div><small>{{ t('copy.authorizations') }}</small><h2>{{ t('copy.strategyAuthorizations') }}</h2></div></div><div class="table-wrap"><table><thead><tr><th>{{ t('copy.strategy') }}</th><th>{{ t('copy.mode') }}</th><th>{{ t('copy.limit') }}</th><th>{{ t('copy.validUntil') }}</th><th>{{ t('copy.status') }}</th></tr></thead><tbody><tr v-for="row in data.authorizations" :key="row.id"><td>{{ row.strategy_id }}</td><td>{{ label('status', row.mode) }}</td><td>${{ number(row.notional_cap_usd, { maximumFractionDigits: 10 }) }}</td><td>{{ date(row.expires_at) }}</td><td><StatusBadge :status="row.status" /></td></tr><tr v-if="!data.authorizations.length"><td colspan="5" class="empty-state">{{ t('copy.noAuthorizations') }}</td></tr></tbody></table></div></section>
  </div>
</template>
