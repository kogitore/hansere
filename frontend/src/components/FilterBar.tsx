import { Button } from '@ui-sdk/react/button'
import { useI18n } from '../i18n/I18nProvider.tsx'

export type FilterOption = { value: string; label: string }

export type FilterColumn = {
  id: string
  label: string
  options: FilterOption[]
  selected: string[]
  multiple: boolean
}

export function FilterBar({
  columns,
  onChange,
  onClear,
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
  const anySelected = columns.some((column) => column.selected.length > 0)
  return (
    <div className="filter-bar" role="group" aria-label={t('common.filters.label')}>
      {columns.map((column) => {
        const domId = `${idPrefix}${column.id}`
        const selected = column.multiple ? column.selected : (column.selected[0] ?? '')
        return (
          <div className="filter-field" key={column.id}>
            <label htmlFor={domId}>{column.label}</label>
            <select
              id={domId}
              multiple={column.multiple}
              value={selected}
              onChange={(event) => {
                if (column.multiple) {
                  const next = Array.from(event.target.selectedOptions).map((option) => option.value)
                  onChange(column.id, next)
                  return
                }
                onChange(column.id, event.target.value.length === 0 ? [] : [event.target.value])
              }}
            >
              {column.multiple ? null : <option value="">{t('common.filters.any')}</option>}
              {column.options.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
            <Button disabled={column.selected.length === 0} onClick={() => onClear(column.id)}>
              {t('common.filters.clear', { column: column.label })}
            </Button>
          </div>
        )
      })}
      <Button disabled={!anySelected} onClick={onClearAll}>
        {t('common.filters.clearAll')}
      </Button>
    </div>
  )
}
