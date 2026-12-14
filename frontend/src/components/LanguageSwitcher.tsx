import { Globe } from 'lucide-react'
import {
  Menu,
  MenuContent,
  MenuGroupLabel,
  MenuItemIndicator,
  MenuRadioGroup,
  MenuRadioItem,
  MenuTrigger,
} from '@ui-sdk/react/menu'
import { Radio, RadioGroup, RadioIndicator } from '@ui-sdk/react/radio'
import type { Locale } from '../i18n/locale.ts'
import { useI18n } from '../i18n/I18nProvider.tsx'

const languages: ReadonlyArray<{ value: Locale; label: string }> = [
  { value: 'en', label: 'English' },
  { value: 'zh-Hant', label: '繁體中文' },
]

function useLanguage() {
  const { locale, setLocale, t } = useI18n()
  function choose(next: string | null) {
    if (next === 'en' || next === 'zh-Hant') void setLocale(next)
  }
  return { locale, choose, label: t('common.language') }
}

export function LanguageMenuGroup() {
  const { locale, choose, label } = useLanguage()
  return (
    <MenuRadioGroup name="language" value={locale} onValueChange={choose}>
      <MenuGroupLabel>{label}</MenuGroupLabel>
      {languages.map((language) => (
        <MenuRadioItem key={language.value} value={language.value} closeOnSelect>
          <MenuItemIndicator />
          {language.label}
        </MenuRadioItem>
      ))}
    </MenuRadioGroup>
  )
}

export function LanguageRadioGroup() {
  const { locale, choose, label } = useLanguage()
  return (
    <RadioGroup aria-label={label} value={locale} onValueChange={choose}>
      {languages.map((language) => (
        <label key={language.value}>
          <Radio value={language.value}>
            <RadioIndicator />
          </Radio>
          {language.label}
        </label>
      ))}
    </RadioGroup>
  )
}

export function LanguageMenu() {
  const { label } = useLanguage()
  return (
    <Menu>
      <MenuTrigger className="language-button" aria-label={label} title={label}>
        <Globe aria-hidden="true" />
      </MenuTrigger>
      <MenuContent align="end">
        <LanguageMenuGroup />
      </MenuContent>
    </Menu>
  )
}
