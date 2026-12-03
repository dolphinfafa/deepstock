<script setup lang="ts">
defineProps<{ status: string }>()

function tone(value: string) {
  if (/\u5b8c\u6210|completed|done|ok|active|\u89c2\u5bdf|observation|current/i.test(value)) return 'positive'
  if (/\u963b\u585e|blocked|\u5931\u8d25|failed|error|reject|\u672a\u901a\u8fc7/i.test(value)) return 'negative'
  if (/research|\u7814\u7a76|\u8ba1\u5212|planned|pending/i.test(value)) return 'neutral'
  return 'warning'
}
</script>

<template><span :class="['status-badge', tone(status)]">{{ status }}</span></template>
