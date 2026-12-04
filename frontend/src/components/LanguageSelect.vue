<script setup lang="ts">
import { selectLanguage, useDisplay } from '../i18n'
import { languages } from '../language'

const { t, locale } = useDisplay()

function onChange(event: Event) {
  selectLanguage((event.target as HTMLSelectElement).value)
}
</script>

<template>
  <label class="language-select">
    <span>{{ t('language') }}</span>
    <select :value="locale" @change="onChange">
      <option v-for="language in languages" :key="language" :value="language" :lang="language">
        {{ t('languageName', {}, { locale: language }) }}
      </option>
    </select>
  </label>
</template>
