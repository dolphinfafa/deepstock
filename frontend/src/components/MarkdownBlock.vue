<script setup lang="ts">
import { computed, ref, watchEffect } from 'vue'
import DOMPurify from 'dompurify'
import { marked } from 'marked'
import { useDisplay } from '../i18n'

const { t, number } = useDisplay()

const props = defineProps<{ content: string; collapsibleTables?: boolean }>()
const container = ref<HTMLElement>()
marked.setOptions({ gfm: true, breaks: true })
const html = computed(() => {
  const clean = DOMPurify.sanitize(marked.parse(props.content) as string)
  if (!props.collapsibleTables) return clean
  const document = new DOMParser().parseFromString(clean, 'text/html')
  document.querySelectorAll('table').forEach((table) => {
    const details = document.createElement('details')
    details.className = 'report-table'
    const summary = document.createElement('summary')
    const wrap = document.createElement('div')
    wrap.className = 'table-wrap'
    table.replaceWith(details)
    wrap.append(table)
    details.append(summary, wrap)
  })
  return DOMPurify.sanitize(document.body.innerHTML)
})
const hasTables = computed(() => props.collapsibleTables && html.value.includes('class="report-table"'))

watchEffect(() => {
  if (!hasTables.value) return
  // Change the summary after Vue updates the HTML so a locale switch keeps open tables open.
  container.value?.querySelectorAll('details.report-table > summary').forEach((summary, index) => {
    summary.textContent = t('copy.tableToggle', {
      index: number(index + 1),
      count: number(summary.parentElement?.querySelectorAll('tbody tr').length ?? 0),
    })
  })
}, { flush: 'post' })
function toggleTables(open: boolean) {
  container.value?.querySelectorAll<HTMLDetailsElement>('details.report-table').forEach((table) => { table.open = open })
}
</script>

<template>
  <div v-if="hasTables" class="report-table-actions"><button class="secondary-button" @click="toggleTables(true)">{{ t('copy.expandTables') }}</button><button class="secondary-button" @click="toggleTables(false)">{{ t('copy.collapseTables') }}</button></div>
  <div ref="container" class="markdown" v-html="html" />
</template>
