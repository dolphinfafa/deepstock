import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'
import { createI18n } from 'vue-i18n'
import {
  languagePreferenceKey, languages, readLanguagePreference, resolveLanguage, saveLanguagePreference,
} from '../src/language.ts'

test('an explicit valid preference wins and invalid preferences use browser order', () => {
  assert.equal(resolveLanguage('en', ['zh-TW']), 'en')
  assert.equal(resolveLanguage('zh-Hant', ['en-US']), 'zh-Hant')
  assert.equal(resolveLanguage('xx', ['fr-FR', 'zh-HK', 'en']), 'zh-Hant')
  assert.equal(resolveLanguage(null, ['fr-FR', 'en-US', 'zh-TW']), 'en')
  assert.equal(resolveLanguage(null, ['ko-KR']), 'en')
  assert.equal(resolveLanguage(null, []), 'en')
})

test('Chinese regions and explicit scripts resolve independently', () => {
  for (const tag of ['zh-TW', 'zh-MO', 'zh-Hant-CN', 'ZH-hant']) {
    assert.equal(resolveLanguage(null, [tag]), 'zh-Hant')
  }
  for (const tag of ['zh', 'zh-SG', 'zh-CN', 'zh-Hans-TW']) {
    assert.equal(resolveLanguage(null, [tag]), 'zh-Hans')
  }
})

test('browser storage persists a selection and can fail without blocking display', () => {
  const items = new Map()
  const storage = () => ({ getItem: (key) => items.get(key) ?? null, setItem: (key, value) => items.set(key, value) })
  assert.equal(readLanguagePreference(storage), null)
  saveLanguagePreference('zh-Hans', storage)
  assert.equal(items.get(languagePreferenceKey), 'zh-Hans')
  assert.equal(readLanguagePreference(storage), 'zh-Hans')

  const unavailable = () => { throw new Error('Storage is unavailable') }
  assert.equal(readLanguagePreference(unavailable), null)
  assert.doesNotThrow(() => saveLanguagePreference('en', unavailable))
})

function flatten(catalog, prefix = '') {
  return Object.fromEntries(Object.entries(catalog).flatMap(([name, value]) => {
    const key = prefix + name
    return typeof value === 'string' ? [[key, value]] : Object.entries(flatten(value, `${key}.`))
  }))
}

function placeholders(message) {
  return [...new Set([...message.matchAll(/\{([a-z][a-zA-Z]*)\}/g)].map((match) => match[1]))].sort()
}

test('every language compiles and has the same keys and interpolation parameters', () => {
  const messages = Object.fromEntries(languages.map((locale) => [locale,
    JSON.parse(readFileSync(new URL(`../src/locales/${locale}.json`, import.meta.url), 'utf8')),
  ]))
  const english = flatten(messages.en)
  const i18n = createI18n({ legacy: false, locale: 'en', fallbackLocale: false, messages })
  for (const locale of languages) {
    i18n.global.locale.value = locale
    const catalog = flatten(messages[locale])
    assert.deepEqual(Object.keys(catalog).sort(), Object.keys(english).sort(), locale)
    for (const [key, message] of Object.entries(catalog)) {
      assert.ok(message.trim(), `${locale}: ${key}`)
      assert.deepEqual(placeholders(message), placeholders(english[key]), `${locale}: ${key}`)
      const params = Object.fromEntries(placeholders(message).map((name) => [name, `[[${name}]]`]))
      const translated = i18n.global.t(key, params)
      assert.equal(translated, message.replace(/\{([a-z][a-zA-Z]*)\}/g, (_, name) => params[name]), `${locale}: ${key}`)
    }
  }
})
