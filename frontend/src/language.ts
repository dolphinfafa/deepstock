export const languages = ['en', 'zh-Hans', 'zh-Hant'] as const
export type Language = typeof languages[number]

export const languagePreferenceKey = 'deepstock.display-language'

export function isLanguage(value: unknown): value is Language {
  return languages.some((language) => language === value)
}

export function resolveLanguage(saved: unknown, preferences: readonly string[]): Language {
  if (isLanguage(saved)) return saved
  for (const preference of preferences) {
    const [language, ...subtags] = preference.toLowerCase().split('-')
    if (language === 'en') return 'en'
    if (language === 'zh') {
      if (subtags.includes('hant')) return 'zh-Hant'
      if (subtags.includes('hans')) return 'zh-Hans'
      return subtags.some((tag) => ['tw', 'hk', 'mo'].includes(tag)) ? 'zh-Hant' : 'zh-Hans'
    }
  }
  return 'en'
}

export function readLanguagePreference(getStorage: () => Pick<Storage, 'getItem'>): string | null {
  try { return getStorage().getItem(languagePreferenceKey) }
  catch { return null }
}

export function saveLanguagePreference(language: Language, getStorage: () => Pick<Storage, 'setItem'>) {
  try { getStorage().setItem(languagePreferenceKey, language) }
  catch { /* Keep the selection for the current page when storage is unavailable. */ }
}
