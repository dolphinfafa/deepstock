<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { eventsUrl } from '../api'
import { useAuthStore } from '../stores/auth'
import { useLiveStore } from '../stores/live'
import LanguageSelect from './LanguageSelect.vue'
import { useDisplay } from '../i18n'

const { t, locale } = useDisplay()
const navigation = ref<HTMLElement>()

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const live = useLiveStore()
let source: EventSource | null = null

const links = [
  { to: '/', key: 'library', icon: '◫' },
  { to: '/frozen-strategies', key: 'frozen-library', icon: '□' },
  { to: '/reports', key: 'reports', icon: '≡' },
  { to: '/data', key: 'data', icon: '▤' },
  { to: '/execution', key: 'execution', icon: '↗' },
  { to: '/alerts', key: 'alerts', icon: '!' },
  { to: '/system', key: 'system', icon: '⌁' },
]

async function logout() {
  await auth.logout()
  await router.push('/login')
}

function revealCurrentPage() {
  const nav = navigation.value
  const item = nav?.querySelector<HTMLElement>('a.active')
  if (!nav || !item || nav.scrollWidth <= nav.clientWidth) return
  const viewport = nav.getBoundingClientRect()
  const current = item.getBoundingClientRect()
  if (current.left < viewport.left) nav.scrollLeft += current.left - viewport.left
  else if (current.right > viewport.right) nav.scrollLeft += current.right - viewport.right
}
watch([() => route.path, locale], revealCurrentPage, { flush: 'post' })

onMounted(() => {
  revealCurrentPage()
  source = new EventSource(eventsUrl, { withCredentials: true })
  source.addEventListener('open', () => (live.connected = true))
  source.addEventListener('error', () => (live.connected = false))
  source.addEventListener('update', () => live.bump())
})

onBeforeUnmount(() => source?.close())
</script>

<template>
  <div class="app-frame">
    <aside class="sidebar">
      <RouterLink class="brand" to="/">
        <span class="brand-mark">DS</span>
        <span><strong>Deepstock</strong><small>{{ t('copy.brandTag') }}</small></span>
      </RouterLink>
      <nav ref="navigation">
        <RouterLink
          v-for="link in links"
          :key="link.to"
          :to="link.to"
          :aria-current="route.name === link.key ? 'page' : undefined"
          :class="{ active: link.to === '/' ? route.path === '/' : route.path.startsWith(link.to) }"
        >
          <span class="nav-icon">{{ link.icon }}</span>{{ t(`pages.${link.key}`) }}
        </RouterLink>
      </nav>
      <LanguageSelect />
      <div class="sidebar-foot">
        <span :class="['connection-dot', { online: live.connected }]" />
        {{ t(live.connected ? 'copy.liveConnection' : 'copy.reconnecting') }}
        <button class="link-button" @click="logout">{{ t('copy.signOut', { username: auth.user?.username ?? '' }) }}</button>
      </div>
    </aside>
    <main class="main-panel"><slot /></main>
  </div>
</template>
