import { Button } from '@ui-sdk/react/button'
import { Field, FieldLabel } from '@ui-sdk/react/field'
import { Textarea } from '@ui-sdk/react/textarea'
import { useState } from 'react'
import { client, type ErrorResponse, type SupplierPublicKey } from '../api/client.ts'
import { fetchAllPages } from '../api/pages.ts'
import { useCurrentUser } from '../app/AuthProvider.tsx'
import type { MessageKey } from '../i18n/catalog.ts'
import { useI18n } from '../i18n/I18nProvider.tsx'
import { useApi } from './apiQuery.ts'
import { DataTable } from './DataTable.tsx'
import { EmptyState } from './EmptyState.tsx'
import { ErrorAlert } from './ErrorAlert.tsx'
import { settle } from './errors.ts'
import { formatDateTime } from './format.ts'

const statusKey = {
  pending: 'suppliers.publicKeys.status.pending',
  active: 'suppliers.publicKeys.status.active',
  retired: 'suppliers.publicKeys.status.retired',
  revoked: 'suppliers.publicKeys.status.revoked',
} as const satisfies Record<SupplierPublicKey['status'], MessageKey>

const usageKey = {
  encrypt_and_verify: 'suppliers.publicKeys.usage.encrypt_and_verify',
  verify_only: 'suppliers.publicKeys.usage.verify_only',
  none: 'suppliers.publicKeys.usage.none',
} as const satisfies Record<SupplierPublicKey['usage'], MessageKey>

function canConfirm(row: SupplierPublicKey): boolean {
  if (row.status !== 'pending' || row.revoked_at !== null || row.pending_expires_at === null) return false
  const now = Date.now()
  if (Date.parse(row.pending_expires_at) <= now) return false
  if (row.key_expires_at !== null && Date.parse(row.key_expires_at) <= now) return false
  return true
}

export function PublicKeysPanel({ supplierId }: { supplierId: number }) {
  const { t } = useI18n()
  const user = useCurrentUser()
  const guest = user.is_guest
  const core = user.role === 'core'
  const [armor, setArmor] = useState('')
  const [replacesId, setReplacesId] = useState<number | null>(null)
  const [error, setError] = useState<ErrorResponse | null>(null)
  const [saving, setSaving] = useState(false)
  const keys = useApi(
    (signal) =>
      fetchAllPages(
        (window, next) =>
          client.GET('/api/suppliers/{supplier_id}/public-keys', {
            params: { path: { supplier_id: supplierId }, query: window },
            signal: next,
          }),
        signal,
      ),
    [supplierId],
  )
  const rows = keys.data ?? []
  const replacing = rows.find((row) => row.id === replacesId) ?? null

  async function addKey() {
    if (guest || armor.trim().length === 0) return
    setSaving(true)
    setError(null)
    const body: { armored_public_key: string; replaces_id?: number } = { armored_public_key: armor }
    if (replacesId !== null) body.replaces_id = replacesId
    const result = await settle<SupplierPublicKey>(
      client.POST('/api/suppliers/{supplier_id}/public-keys', {
        params: { path: { supplier_id: supplierId } },
        body,
      }),
    )
    setSaving(false)
    if ('error' in result) {
      setError(result.error)
      return
    }
    setArmor('')
    setReplacesId(null)
    keys.reload()
  }

  async function postAction(keyId: number, action: 'confirm' | 'revoke') {
    if (guest) return
    setSaving(true)
    setError(null)
    const result =
      action === 'confirm'
        ? await settle<SupplierPublicKey>(
            client.POST('/api/suppliers/{supplier_id}/public-keys/{key_id}/confirm', {
              params: { path: { supplier_id: supplierId, key_id: keyId } },
            }),
          )
        : await settle<SupplierPublicKey>(
            client.POST('/api/suppliers/{supplier_id}/public-keys/{key_id}/revoke', {
              params: { path: { supplier_id: supplierId, key_id: keyId } },
            }),
          )
    setSaving(false)
    if ('error' in result) {
      setError(result.error)
      return
    }
    if (replacesId === keyId) setReplacesId(null)
    keys.reload()
  }

  return (
    <section className="section-block" aria-label={t('suppliers.publicKeys.title')}>
      <h2>{t('suppliers.publicKeys.title')}</h2>
      <p>{t('suppliers.publicKeys.hint')}</p>
      {keys.status === 'loading' ? <p>{t('suppliers.publicKeys.loading')}</p> : null}
      {keys.status === 'error' ? <ErrorAlert error={keys.error} /> : null}
      {keys.status === 'ready' && rows.length === 0 ? <EmptyState title={t('suppliers.publicKeys.empty')} /> : null}
      {keys.status === 'ready' && rows.length > 0 ? (
        <DataTable caption={t('suppliers.publicKeys.caption')}>
          <thead>
            <tr>
              <th scope="col">{t('suppliers.publicKeys.fingerprint')}</th>
              <th scope="col">{t('suppliers.publicKeys.expires')}</th>
              <th scope="col">{t('suppliers.publicKeys.algorithm')}</th>
              <th scope="col">{t('suppliers.publicKeys.status')}</th>
              <th scope="col">{t('suppliers.publicKeys.usage')}</th>
              <th scope="col">
                <span className="sr-only">{t('common.actions')}</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.id}>
                <td className="nowrap">{row.fingerprint}</td>
                <td className="nowrap">
                  {row.key_expires_at === null ? t('suppliers.publicKeys.noExpiry') : formatDateTime(row.key_expires_at)}
                </td>
                <td>{row.algorithm}</td>
                <td className="nowrap">{t(statusKey[row.status])}</td>
                <td className="nowrap">{t(usageKey[row.usage])}</td>
                <td className="row-actions">
                  {guest ? null : (
                    <>
                      {row.status === 'active' ? (
                        <Button aria-label={t('suppliers.publicKeys.replaceName', { fingerprint: row.fingerprint })} disabled={saving} onClick={() => setReplacesId(row.id)}>
                          {t('suppliers.publicKeys.replace')}
                        </Button>
                      ) : null}
                      {row.status !== 'revoked' ? (
                        <Button aria-label={t('suppliers.publicKeys.revokeName', { fingerprint: row.fingerprint })} disabled={saving} onClick={() => { void postAction(row.id, 'revoke') }}>
                          {t('suppliers.publicKeys.revoke')}
                        </Button>
                      ) : null}
                      {core && canConfirm(row) ? (
                        <Button aria-label={t('suppliers.publicKeys.confirmName', { fingerprint: row.fingerprint })} disabled={saving} onClick={() => { void postAction(row.id, 'confirm') }}>
                          {t('suppliers.publicKeys.confirm')}
                        </Button>
                      ) : null}
                    </>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </DataTable>
      ) : null}
      {guest ? <p>{t('suppliers.publicKeys.guest')}</p> : null}
      {guest ? null : (
        <>
          {replacing !== null ? (
            <p>
              {t('suppliers.publicKeys.replacing', { fingerprint: replacing.fingerprint })}{' '}
              <Button disabled={saving} onClick={() => setReplacesId(null)}>
                {t('common.cancel')}
              </Button>
            </p>
          ) : null}
          <ErrorAlert error={error} />
          <Field>
            <FieldLabel>{t('suppliers.publicKeys.pasteLabel')}</FieldLabel>
            <Textarea value={armor} onValueChange={setArmor} disabled={saving} />
          </Field>
          <Button
            data-variant="solid"
            disabled={saving || armor.trim().length === 0}
            onClick={() => {
              void addKey()
            }}
          >
            {t('suppliers.publicKeys.add')}
          </Button>
        </>
      )}
    </section>
  )
}
