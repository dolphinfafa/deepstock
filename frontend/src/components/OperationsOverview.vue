<script setup lang="ts">
import { onMounted, onUnmounted, ref, watch } from 'vue'
import { useIntervalFn } from '@vueuse/core'
import { api } from '../api'
import { useDisplay } from '../i18n'
import { useLiveStore } from '../stores/live'

type Status = { state: string }
type Observation = Status & {
  date?: string; sessions?: number; minimum_sessions?: number; captured_at?: string
  risk_review_passed?: boolean; windows?: number; negative_windows?: number; maximum_negative_windows?: number
  segment?: number; switches?: number; minimum_switches?: number; coverage_failures?: number; review_ready?: boolean
}
type Progress = Status & { checked?: number; total?: number; updated_at?: string }
type Overview = {
  as_of: string; expected_xnys: string; catalog_versions: number
  observations: { defensive: Observation; adx: Observation }
  tasks: (Status & { task: string; node: string; finished_at?: string; duration_seconds?: number })[]
  sec: Status & {
    verified_at?: string; pilot_through?: string; complete_sessions?: number
    lag_minutes?: number; development_events?: number; evaluations?: number; stage?: string
  }
  cn: {
    scope: string; issuers: Progress; sessions: Progress
    admission: Status & { mode?: string; issue_types?: number; verified_versions?: number; checked_at?: string }
  }[]
}

const { t, date, number, formatDate } = useDisplay()
const live = useLiveStore()
const status = ref<Overview>()
const failed = ref(false)
const pending = ref(false)
const tracks = ['defensive', 'adx'] as const
const inputs = ['issuers', 'sessions'] as const
const controller = new AbortController()
function local(iso?: string) {
  return iso ? formatDate(new Date(iso), 'Asia/Shanghai', true, false) : '—'
}
function duration(seconds: number) {
  if (seconds < 60) return t('ops.duration', { count: number(seconds) })
  return t('ops.minutes', { count: number(Math.floor(seconds / 60)) }) +
    (seconds % 60 ? ' ' + t('ops.duration', { count: number(seconds % 60) }) : '')
}
function tone(state: string) {
  if (['current', 'completed', 'verified'].includes(state)) return 'positive'
  if (['blocked', 'invalid', 'failed'].includes(state)) return 'negative'
  if (['unavailable', 'skipped', 'in_progress', 'events_verified'].includes(state)) return 'neutral'
  return 'warning'
}
async function refresh() {
  if (pending.value || document.hidden) return
  pending.value = true
  try {
    status.value = await api<Overview>('/operations', { signal: controller.signal, cache: 'no-store' })
    failed.value = false
  } catch {
    if (!controller.signal.aborted) {
      failed.value = true
      status.value = undefined
    }
  } finally {
    pending.value = false
  }
}
onMounted(() => {
  refresh()
  document.addEventListener('visibilitychange', refresh)
})
watch(() => live.revision, refresh)
useIntervalFn(refresh, 60_000)
onUnmounted(() => {
  controller.abort()
  document.removeEventListener('visibilitychange', refresh)
})
</script>

<template>
  <section class="operations panel" :aria-label="t('ops.title')" :aria-busy="pending">
    <div class="bar top">
      <div>
        <small>{{ t('ops.caption') }}</small>
        <h2>{{ t('ops.title') }}</h2>
      </div>
      <div class="bar tools">
        <time v-if="status" :datetime="status.as_of">{{ t('ops.clock', { time: local(status.as_of) }) }}</time>
        <button type="button" class="secondary-button" :disabled="pending" @click="refresh">
          {{ t(pending ? 'ops.loading' : 'ops.refresh') }}
        </button>
      </div>
    </div>
    <p v-if="failed" role="alert" class="form-error">{{ t('ops.failedLoad') }}</p>
    <template v-if="status">
      <div class="meta bar">
        <span>{{ t('ops.expected') }} <strong>{{ date(status.expected_xnys) }}</strong></span>
        <span>{{ t('ops.catalog') }} <strong>{{ number(status.catalog_versions) }}</strong></span>
      </div>
      <div class="columns">
        <article>
          <h3>{{ t('ops.observations') }}</h3>
          <div class="track" v-for="key in tracks" :key="key">
            <div class="bar">
              <h4>{{ t('ops.' + key) }}</h4>
              <span class="status-badge" :class="tone(status.observations[key].state)">
                {{ t('ops.' + status.observations[key].state) }}
              </span>
            </div>
            <template v-if="status.observations[key].date">
              <div class="bar metric">
                <time :datetime="status.observations[key].date">{{ date(status.observations[key].date) }}</time>
                <span>{{ t('ops.effective') }} <strong>{{ number(status.observations[key].sessions) }}</strong>
                  / {{ number(status.observations[key].minimum_sessions) }}</span>
              </div>
              <progress :aria-label="t('ops.' + key) + ' ' + t('ops.effective')"
                :max="status.observations[key].minimum_sessions"
                :value="Math.min(status.observations[key].sessions ?? 0, status.observations[key].minimum_sessions ?? 0)" />
              <p v-if="key === 'defensive'" :class="{ attention: !status.observations.defensive.risk_review_passed ||
                (status.observations.defensive.negative_windows ?? 0) > (status.observations.defensive.maximum_negative_windows ?? 0) }">
                {{ t('ops.windows', { count: status.observations.defensive.negative_windows,
                  total: status.observations.defensive.windows, limit: status.observations.defensive.maximum_negative_windows }) }}
                · {{ t(status.observations.defensive.risk_review_passed ? 'ops.reviewed' : 'ops.reviewPending') }}
              </p>
              <p v-else>
                {{ t('ops.segment', { segment: status.observations.adx.segment, switches: status.observations.adx.switches,
                  minimum: status.observations.adx.minimum_switches, failures: status.observations.adx.coverage_failures }) }}
              </p>
            </template>
          </div>
        </article>
        <article>
          <h3>{{ t('ops.receipts') }}</h3>
          <div class="receipt bar" v-for="row in status.tasks" :key="row.task">
            <div>
              <h4>{{ t('ops.' + row.task) }}</h4>
              <p>{{ t('ops.' + row.node) }} · <time :datetime="row.finished_at">{{ local(row.finished_at) }}</time>
                <template v-if="row.duration_seconds != null"> · {{ duration(row.duration_seconds) }}</template>
              </p>
            </div>
            <span class="status-badge" :class="tone(row.state)">{{ t('ops.' + row.state) }}</span>
          </div>
        </article>
      </div>
      <div class="bar divider">
        <h3>{{ t('ops.research') }}</h3>
        <span>{{ t('ops.locked') }}</span>
      </div>
      <div class="columns research">
        <article>
          <div class="bar">
            <h4>{{ t('ops.sec') }}</h4>
            <span class="status-badge" :class="tone(status.sec.stage ?? status.sec.state)">
              {{ t('ops.' + (status.sec.stage ?? status.sec.state)) }}
            </span>
          </div>
          <template v-if="status.sec.state === 'verified'">
            <p>{{ t('ops.pilot', { day: date(status.sec.pilot_through), count: number(status.sec.complete_sessions) }) }}</p>
            <dl>
              <div><dt>{{ t('ops.devEvents') }}</dt><dd>{{ number(status.sec.development_events) }}</dd></div>
              <div><dt>{{ t('ops.lag') }}</dt><dd>{{ t('ops.minutes', { count: status.sec.lag_minutes }) }}</dd></div>
              <div><dt>{{ t('ops.evaluations') }}</dt><dd>{{ status.sec.evaluations }} / 4</dd></div>
            </dl>
            <p>{{ t('ops.power') }}</p>
            <p>{{ t('ops.verifiedAt', { time: local(status.sec.verified_at) }) }}</p>
          </template>
        </article>
        <article>
          <h4>{{ t('ops.cn') }}</h4>
          <div class="scope" v-for="group in status.cn" :key="group.scope">
            <div class="bar">
              <strong>{{ t('ops.' + group.scope) }}</strong>
              <span class="status-badge" :class="tone(group.admission.state)">
                {{ group.admission.mode ? t('ops.audit.' + group.admission.mode) + ' · ' : '' }}{{ t('ops.' + group.admission.state) }}
              </span>
            </div>
            <p v-if="group.admission.issue_types">{{ t('ops.issues', { count: group.admission.issue_types,
              versions: number(group.admission.verified_versions) }) }}</p>
            <div class="capture" v-for="name in inputs" :key="name">
              <div class="bar">
                <span>{{ t('ops.' + name) }}</span>
                <span v-if="group[name].total">
                  {{ number(group[name].checked) }} / {{ number(group[name].total) }} · {{ t('ops.' + group[name].state) }}
                </span>
                <span v-else>{{ t('ops.' + group[name].state) }}</span>
              </div>
              <progress v-if="group[name].total" :aria-label="t('ops.' + group.scope) + ' ' + t('ops.' + name)"
                :max="group[name].total" :value="group[name].checked" />
              <time v-if="group[name].updated_at" :datetime="group[name].updated_at">{{ local(group[name].updated_at) }}</time>
            </div>
          </div>
        </article>
      </div>
    </template>
  </section>
</template>

<style scoped>
.operations { font-size: 13px; font-variant-numeric: tabular-nums; }
.bar { display: flex; align-items: center; justify-content: space-between; gap: 6px 14px; flex-wrap: wrap; }
.top small { color: var(--gold); font: 500 10px monospace; letter-spacing: .12em; }
h2, h3, h4, p, dl, dd { margin: 0; }
h2 { margin-top: 4px; font-size: 21px; }
h3 { font-size: 16px; }
h4 { font-size: 14px; font-weight: 550; }
p, dt, time, .divider span, .capture, .metric { color: #a6b6c1; font-size: 12px; line-height: 1.55; }
p { margin-top: 5px; }
.tools button { padding: 7px 13px; font-size: 12px; min-height: 36px; }
.attention { color: #e5c473; }
.meta { margin: 20px 0 24px; padding: 13px 16px; background: var(--panel-2); color: #b9c7d0; }
.meta strong, .metric strong { color: #f0f5f8; margin-left: 6px; font-size: 15px; }
.columns { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 30px; }
.columns h3 { margin-bottom: 13px; }
.track, .receipt { padding: 12px 0; border-top: 1px solid var(--line); }
.track:last-child, .receipt:last-child { padding-bottom: 0; }
.receipt { min-height: 66px; }
.receipt p { margin-top: 2px; }
.status-badge { font-size: 11px; letter-spacing: 0; white-space: normal; }
.metric { margin: 10px 0 6px; }
.metric time { font-size: 15px; color: #e5edf1; }
progress { width: 100%; display: block; height: 5px; border: 0; appearance: none; background: #2c404c; color: var(--teal); }
progress::-webkit-progress-bar { background: #2c404c; }
progress::-webkit-progress-value { background: var(--teal); }
progress::-moz-progress-bar { background: var(--teal); }
.divider { border-top: 1px solid var(--line); margin: 24px 0 18px; padding-top: 22px; }
.research article { min-width: 0; border-left: 2px solid var(--line); padding-left: 15px; }
dl { display: flex; margin: 20px 0; flex-wrap: wrap; gap: 18px 32px; }
dd { font-size: 19px; font-weight: 500; margin-top: 4px; }
.scope { margin-top: 13px; }
.scope + .scope { border-top: 1px solid var(--line); padding-top: 12px; }
.capture { margin-top: 8px; }
.capture progress { margin: 4px 0; }
.capture time { font-size: 11px; }
@media (max-width: 1090px) {
  .columns { grid-template-columns: minmax(0, 1fr); gap: 26px; }
}
@media (max-width: 590px) {
  .operations { padding: 16px; }
  .tools { width: 100%; margin-top: 9px; }
  .meta { padding: 10px; }
  .receipt { gap: 8px; }
  .research article { border: none; padding: 0; }
}
</style>
