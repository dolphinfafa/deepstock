import { computed } from 'vue'
import { createI18n, useI18n } from 'vue-i18n'
import { ApiError } from './api'
import en from './locales/en.json'
import zhHans from './locales/zh-Hans.json'
import zhHant from './locales/zh-Hant.json'
import { isLanguage, readLanguagePreference, resolveLanguage, saveLanguagePreference } from './language'

const storage = () => window.localStorage
const browserPreferences = navigator.languages?.length ? navigator.languages : [navigator.language]
const messages = { en, 'zh-Hans': zhHans, 'zh-Hant': zhHant }

export const i18n = createI18n({
  legacy: false,
  locale: resolveLanguage(readLanguagePreference(storage), browserPreferences),
  fallbackLocale: 'en',
  messages,
})

export function selectLanguage(value: unknown) {
  if (!isLanguage(value)) return
  i18n.global.locale.value = value
  saveLanguagePreference(value, storage)
}

export function marketSearchNames(value: string) {
  const key = value.toLowerCase() as keyof typeof en.labels.market
  if (!Object.hasOwn(en.labels.market, key)) return value
  return Object.values(messages).map((catalog) => catalog.labels.market[key]).join(' ')
}

type Labels = keyof typeof en.labels

const legacyStatuses: Record<string, string> = {
  '\u5b8c\u6210': 'completed',
  '\u5df2\u5b8c\u6210': 'completed',
  '\u672a\u901a\u8fc7': 'failed',
  '\u5931\u8d25': 'failed',
  '\u7814\u7a76': 'research_only',
  '\u51bb\u7ed3': 'frozen',
  '\u89c2\u5bdf': 'shadow_observation',
  '\u963b\u585e': 'blocked',
}

const errorLabels: Record<string, string> = {
  'invalid username or password': 'loginInvalid',
  'too many failed login attempts': 'loginRate',
  'authentication required': 'authRequired',
  'invalid CSRF token': 'invalidCsrf',
  'password verification failed': 'passwordVerification',
  'current password is incorrect': 'currentPasswordError',
  'new password must be at least 8 characters': 'shortPassword',
  'email alert test has not passed': 'emailTestRequired',
  'email alert settings are incomplete': 'emailIncomplete',
}

export function useDisplay() {
  const { t, locale } = useI18n({ useScope: 'global' })
  const formatLocale = computed(() => locale.value === 'en' ? 'en-GB' : locale.value)

  function label(group: Labels, value: unknown) {
    if (typeof value !== 'string' || !value) return '—'
    const normalized = value.trim().toLowerCase().replace(/[\s-]+/g, '_')
    const key = group === 'status' ? legacyStatuses[normalized] ?? normalized : normalized
    if (Object.hasOwn(en.labels[group], key)) return t(`labels.${group}.${key}`)
    return group === 'metric' ? value.replaceAll('_', ' ') : value
  }

  function number(value: number | null | undefined, options?: Intl.NumberFormatOptions) {
    if (value == null || !Number.isFinite(value)) return '—'
    return new Intl.NumberFormat(formatLocale.value, options).format(value)
  }

  function percent(value: number | null | undefined, digits = 2) {
    return number(value, { style: 'percent', minimumFractionDigits: digits, maximumFractionDigits: digits })
  }

  function date(value?: string | null) {
    return timestamp(value?.slice(0, 10), false)
  }

  // UTC formatting preserves the date and wall-clock time already displayed from the ISO value.
  function timestamp(value?: string | null, includeTime = true, seconds = true) {
    if (!value) return '—'
    const time = includeTime && value.length > 10
    const parsed = new Date(time ? `${value.slice(0, 19)}Z` : `${value.slice(0, 10)}T00:00:00Z`)
    return formatDate(parsed, 'UTC', time, seconds)
  }

  function formatDate(value: Date, timeZone: string, includeTime = true, seconds = true) {
    if (!Number.isFinite(value.getTime())) return '—'
    return new Intl.DateTimeFormat(formatLocale.value, {
      year: 'numeric', month: '2-digit', day: '2-digit', timeZone,
      ...(includeTime ? { hour: '2-digit', minute: '2-digit', ...(seconds ? { second: '2-digit' } : {}), hourCycle: 'h23' } : {}),
    }).format(value)
  }

  function errorText(error: unknown, login = false) {
    if (error instanceof ApiError) {
      const details = error.detail ?? ''
      if (Object.hasOwn(errorLabels, details)) return t(`copy.${errorLabels[details]}`)
      if (error.status === 404) return t('copy.notFound')
      if (details.startsWith('confirmation must equal: ')) {
        return t('copy.confirmMismatch', { phrase: details.slice('confirmation must equal: '.length) })
      }
      if (details.startsWith('email delivery failed:')) return t('copy.emailFailure')
      return details || t('copy.requestFailed', { status: error.status })
    }
    if (error instanceof TypeError) return t('copy.networkError')
    return login ? t('copy.loginFailed') : error instanceof Error ? error.message : t('copy.unknownError')
  }

  return { t, locale, label, number, percent, date, timestamp, formatDate, errorText }
}
