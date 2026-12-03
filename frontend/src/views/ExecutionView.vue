<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import { api } from '../api'
import StatusBadge from '../components/StatusBadge.vue'
import { useAuthStore } from '../stores/auth'
import { useLiveStore } from '../stores/live'

const data = ref<any>(null)
const error = ref('')
const message = ref('')
const password = ref('')
const confirmation = ref('')
const auth = useAuthStore()
const live = useLiveStore()

async function load() { try { data.value = await api('/live/overview'); error.value = '' } catch (reason: any) { error.value = reason.message } }
async function setKillSwitch(enabled: boolean) {
  error.value = ''; message.value = ''
  try {
    await api('/execution/settings', { method: 'POST', csrf: auth.csrfToken, body: JSON.stringify({ password: password.value, global_kill_switch: enabled, confirmation: confirmation.value }) })
    message.value = enabled ? 'The global live-trading kill switch is locked.' : 'The global live-trading kill switch is unlocked. Each strategy still needs valid authorization.'
    password.value = ''; confirmation.value = ''; await load()
  } catch (reason: any) { error.value = reason.message }
}
async function enableLive(enabled: boolean) {
  error.value = ''; message.value = ''
  try {
    await api('/execution/settings', { method: 'POST', csrf: auth.csrfToken, body: JSON.stringify({ password: password.value, live_trading_enabled: enabled, confirmation: confirmation.value }) })
    message.value = enabled ? 'Limited live trading is enabled.' : 'Live trading is disabled.'
    password.value = ''; confirmation.value = ''; await load()
  } catch (reason: any) { error.value = reason.message }
}
onMounted(load)
watch(() => live.revision, load)
</script>

<template>
  <div class="page-wrap"><header class="page-header"><div><div class="eyebrow">EXECUTION CONTROL</div><h1>Execution Center</h1><p>Accounts, positions, orders, and authorizations. Live trading is disabled by default. Paper and live execution are isolated.</p></div></header>
    <div v-if="error" class="form-error">{{ error }}</div><div v-if="message" class="form-success">{{ message }}</div>
    <section v-if="data" class="risk-banner" :class="{ unlocked: !data.settings.global_kill_switch }"><div><small>GLOBAL LIVE GATE</small><strong>{{ data.settings.global_kill_switch ? 'Global kill switch locked' : 'Global kill switch unlocked' }}</strong></div><div><span>Global limit</span><strong>${{ data.settings.live_notional_cap_usd }}</strong></div><div><span>Email notifications</span><strong>{{ data.settings.email_test_passed ? 'Verified' : 'Unverified' }}</strong></div><div><span>Live infrastructure</span><strong>{{ data.settings.live_trading_enabled ? 'Enabled' : 'Disabled' }}</strong></div></section>
    <section v-if="data" class="detail-grid"><article class="panel"><div class="section-title"><div><small>ACCOUNT</small><h2>Latest account snapshot</h2></div><StatusBadge v-if="data.account" :status="data.account.mode" /></div><div v-if="data.account" class="account-grid"><div><span>Net liquidation value</span><strong>{{ data.account.currency }} {{ data.account.net_liquidation?.toLocaleString() }}</strong></div><div><span>Cash</span><strong>{{ data.account.cash?.toLocaleString() }}</strong></div><div><span>Buying power</span><strong>{{ data.account.buying_power?.toLocaleString() }}</strong></div><small>{{ data.account.captured_at?.replace('T', ' ').slice(0, 19) }}</small></div><div v-else class="empty-state">The execution node has not reported an account snapshot.</div></article>
      <article class="panel danger-panel"><div class="section-title"><div><small>RISK CONTROLS</small><h2>Live trading controls</h2></div></div><p>Re-enter the administrator password to change the kill switch or live-trading state. Enabling live trading also requires a successful email test and the specified confirmation phrase.</p><label>Administrator password<input v-model="password" type="password" /></label><label>Confirmation phrase<input v-model="confirmation" placeholder="ENABLE LIVE TRADING 1000.00" /></label><div class="button-row"><button class="danger-button" @click="setKillSwitch(true)">Lock kill switch</button><button class="secondary-button" @click="setKillSwitch(false)">Unlock kill switch</button><button class="secondary-button" @click="enableLive(false)">Disable live trading</button><button class="primary-button" @click="enableLive(true)">Enable live trading</button></div></article></section>
    <section v-if="data" class="panel"><div class="section-title"><div><small>POSITIONS</small><h2>Positions</h2></div></div><div class="table-wrap"><table><thead><tr><th>Symbol</th><th>Quantity</th><th>Market price</th><th>Market value</th><th>Average cost</th></tr></thead><tbody><tr v-for="row in data.positions" :key="row.symbol"><td><strong>{{ row.symbol }}</strong></td><td>{{ row.quantity }}</td><td>{{ row.market_price }}</td><td>{{ row.market_value }}</td><td>{{ row.average_cost }}</td></tr><tr v-if="!data.positions.length"><td colspan="5" class="empty-state">No positions.</td></tr></tbody></table></div></section>
    <section v-if="data" class="panel"><div class="section-title"><div><small>ORDERS</small><h2>Recent orders</h2></div></div><div class="table-wrap"><table><thead><tr><th>Updated</th><th>Symbol</th><th>Side</th><th>Quantity</th><th>Limit price</th><th>Status</th></tr></thead><tbody><tr v-for="row in data.orders" :key="row.id"><td>{{ row.updated_at?.slice(0, 19).replace('T', ' ') }}</td><td>{{ row.symbol }}</td><td>{{ row.action }}</td><td>{{ row.quantity }}</td><td>{{ row.limit_price }}</td><td><StatusBadge :status="row.status" /></td></tr><tr v-if="!data.orders.length"><td colspan="6" class="empty-state">No orders yet.</td></tr></tbody></table></div></section>
    <section v-if="data" class="panel"><div class="section-title"><div><small>AUTHORIZATIONS</small><h2>Strategy authorizations</h2></div></div><div class="table-wrap"><table><thead><tr><th>Strategy</th><th>Mode</th><th>Limit</th><th>Valid until</th><th>Status</th></tr></thead><tbody><tr v-for="row in data.authorizations" :key="row.id"><td>{{ row.strategy_id }}</td><td>{{ row.mode }}</td><td>${{ row.notional_cap_usd }}</td><td>{{ row.expires_at?.slice(0, 10) }}</td><td><StatusBadge :status="row.status" /></td></tr><tr v-if="!data.authorizations.length"><td colspan="5" class="empty-state">No execution authorizations.</td></tr></tbody></table></div></section>
  </div>
</template>
