import { Combobox, ComboboxContent, ComboboxEmpty, ComboboxInput, ComboboxList } from '@ui-sdk/react/combobox'
import { Field, FieldLabel } from '@ui-sdk/react/field'
import { Input } from '@ui-sdk/react/input'
import { Minus, Plus } from 'lucide-react'
import { NumberInput, NumberInputControl, NumberInputDecrement, NumberInputGroup, NumberInputIncrement } from '@ui-sdk/react/number-input'
import { Select, SelectContent, SelectItem, SelectList, SelectTrigger, SelectValue } from '@ui-sdk/react/select'
import type { Product } from '../api/client.ts'
import { useI18n } from '../i18n/I18nProvider.tsx'

export function TextField({
  label,
  value,
  onValueChange,
  type = 'text',
  autoComplete,
  placeholder,
}: {
  label: string
  value: string
  onValueChange: (value: string) => void
  type?: 'text' | 'email' | 'tel' | 'search' | 'date'
  autoComplete?: string
  placeholder?: string
}) {
  return (
    <Field>
      <FieldLabel>{label}</FieldLabel>
      <Input
        type={type}
        value={value}
        onValueChange={onValueChange}
        autoComplete={autoComplete}
        placeholder={placeholder}
      />
    </Field>
  )
}

export function IntegerField({
  label,
  value,
  onValueChange,
  min,
  max,
}: {
  label: string
  value: number | null
  onValueChange: (value: number | null) => void
  min: number
  max?: number
}) {
  const { t } = useI18n()
  return (
    <Field>
      <FieldLabel>{label}</FieldLabel>
      <NumberInput
        value={value}
        onValueChange={onValueChange}
        min={min}
        max={max}
        step={1}
        format={{ maximumFractionDigits: 0 }}
      >
        <NumberInputGroup>
          <NumberInputDecrement aria-label={t('common.decrease', { label })}>
            <Minus aria-hidden="true" focusable="false" />
          </NumberInputDecrement>
          <NumberInputControl />
          <NumberInputIncrement aria-label={t('common.increase', { label })}>
            <Plus aria-hidden="true" focusable="false" />
          </NumberInputIncrement>
        </NumberInputGroup>
      </NumberInput>
    </Field>
  )
}

export function ChoiceField({
  label,
  value,
  onValueChange,
  options,
  placeholder,
}: {
  label: string
  value: string | null
  onValueChange: (value: string | null) => void
  options: { value: string; label: string }[]
  placeholder?: string
}) {
  const { t } = useI18n()
  return (
    <Field>
      <FieldLabel>{label}</FieldLabel>
      <Select value={value} onValueChange={onValueChange} items={options}>
        <SelectTrigger>
          <SelectValue placeholder={placeholder ?? t('common.choose')} />
        </SelectTrigger>
        <SelectContent>
          <SelectList>
            {options.map((option) => (
              <SelectItem key={option.value} value={option.value}>
                {option.label}
              </SelectItem>
            ))}
          </SelectList>
        </SelectContent>
      </Select>
    </Field>
  )
}

export function ProductPicker({
  label,
  products,
  value,
  onValueChange,
}: {
  label: string
  products: Product[]
  value: string | null
  onValueChange: (value: string | null) => void
}) {
  const { t } = useI18n()
  const items = products.map((product) => ({
    value: String(product.id),
    label: t('common.codeName', { code: product.sku, name: product.name }),
    keywords: [product.sku, product.name],
  }))
  return (
    <Field>
      <FieldLabel>{label}</FieldLabel>
      <Combobox items={items} value={value} onValueChange={onValueChange} autoHighlight>
        <ComboboxInput placeholder={t('common.productSearch')} />
        <ComboboxContent>
          <ComboboxEmpty>{t('common.noMatchingProducts')}</ComboboxEmpty>
          <ComboboxList />
        </ComboboxContent>
      </Combobox>
    </Field>
  )
}
