import { Button } from '@ui-sdk/react/button'
import { Checkbox, CheckboxGroup, CheckboxIndicator } from '@ui-sdk/react/checkbox'
import { Popover, PopoverContent, PopoverTitle, PopoverTrigger } from '@ui-sdk/react/popover'
import { Radio, RadioGroup, RadioIndicator } from '@ui-sdk/react/radio'
import { Check, ChevronDown } from 'lucide-react'
import { useI18n } from '../i18n/I18nProvider.tsx'

export type FilterOption = { value: string; label: string }

export type FilterColumn = {
  id: string
  label: string
  options: FilterOption[]
  selected: string[]
  multiple: boolean
}

const ANY = ''

export function FilterBar({
  columns,
  onChange,
  onClearAll,
  idPrefix = 'filter-',
}: {
  columns: FilterColumn[]
  onChange: (id: string, selected: string[]) => void
  onClear: (id: string) => void
  onClearAll: () => void
  idPrefix?: string
}) {
  const { t } = useI18n()
  if (columns.length === 0) return null
  const anySelected = columns.some((column) => column.selected.length > 0)
  return (
    <div className="filter-bar" role="group" aria-label={t('common.filters.label')}>
      {columns.map((column) => (
        <FilterTrigger key={column.id} column={column} domId={`${idPrefix}${column.id}`} onChange={onChange} />
      ))}
      {anySelected ? <Button onClick={onClearAll}>{t('common.filters.clearAll')}</Button> : null}
    </div>
  )
}

function FilterTrigger({
  column,
  domId,
  onChange,
}: {
  column: FilterColumn
  domId: string
  onChange: (id: string, selected: string[]) => void
}) {
  const { t } = useI18n()
  const chosen = column.options.filter((option) => column.selected.includes(option.value))
  const label =
    chosen.length === 0
      ? column.label
      : t('common.filters.value', { column: column.label, value: chosen.length === 1 ? chosen[0].label : chosen.length })
  return (
    <Popover>
      <PopoverTrigger id={domId} className="filter-trigger" disabled={column.options.length === 0}>
        <span className="filter-trigger-label">{label}</span>
        <ChevronDown aria-hidden="true" />
      </PopoverTrigger>
      <PopoverContent className="filter-popover" align="start">
        <PopoverTitle className="sr-only">{column.label}</PopoverTitle>
        {column.multiple ? (
          <CheckboxGroup
            className="filter-options"
            aria-label={column.label}
            value={chosen.map((option) => option.value)}
            onValueChange={(next) => onChange(column.id, next)}
          >
            {column.options.map((option) => (
              <label className="filter-option" data-slot="label" key={option.value}>
                <Checkbox value={option.value}>
                  <CheckboxIndicator>
                    <Check aria-hidden="true" />
                  </CheckboxIndicator>
                </Checkbox>
                <span className="filter-option-text">{option.label}</span>
              </label>
            ))}
          </CheckboxGroup>
        ) : (
          <RadioGroup
            className="filter-options"
            aria-label={column.label}
            value={chosen[0]?.value ?? ANY}
            onValueChange={(next) => onChange(column.id, next === null || next === ANY ? [] : [next])}
          >
            {[{ value: ANY, label: t('common.filters.any') }, ...column.options].map((option) => (
              <label className="filter-option" data-slot="label" key={option.value}>
                <Radio value={option.value}>
                  <RadioIndicator />
                </Radio>
                <span className="filter-option-text">{option.label}</span>
              </label>
            ))}
          </RadioGroup>
        )}
      </PopoverContent>
    </Popover>
  )
}
