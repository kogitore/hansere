import {
  SegmentedControl,
  SegmentedControlIndicator,
  SegmentedControlItem,
} from '@ui-sdk/react/segmented-control'
import type { Locale } from '../i18n/locale.ts'
import { useI18n } from '../i18n/I18nProvider.tsx'

export function LanguageSwitcher() {
  const { locale, setLocale, t } = useI18n()
  return (
    <SegmentedControl
      aria-label={t('common.language')}
      value={locale}
      onValueChange={(next: Locale | null) => {
        if (next === 'en' || next === 'zh-Hant') void setLocale(next)
      }}
      style={{ maxWidth: '100%', minWidth: 0 }}
    >
      <SegmentedControlIndicator />
      <SegmentedControlItem value="en">English</SegmentedControlItem>
      <SegmentedControlItem value="zh-Hant">繁體中文</SegmentedControlItem>
    </SegmentedControl>
  )
}
