import { useCurrentUser } from '../app/AuthProvider.tsx'
import { CertificatePanel } from '../components/CertificatePanel.tsx'
import { PrivateNotesPanel } from '../components/PrivateNotesPanel.tsx'
import { PublicKeysPanel } from '../components/PublicKeysPanel.tsx'
import { EmptyState } from '../components/EmptyState.tsx'
import { PageHeader } from '../components/PageHeader.tsx'
import { useI18n } from '../i18n/I18nProvider.tsx'

export function MyCompanyPage() {
  const user = useCurrentUser()
  const { t } = useI18n()
  const supplierId = user.supplier_id
  const title = user.supplier_name ?? user.username

  return (
    <div className="page-stack">
      {supplierId === null ? (
        <>
          <PageHeader title={title} />
          <EmptyState title={t('satellite.company.unlinked')} />
        </>
      ) : (
        <>
          <CertificatePanel supplierId={supplierId} scoped={false} pageTitle={title} />
          <PublicKeysPanel supplierId={supplierId} />
          <PrivateNotesPanel subject={{ kind: 'supplier', id: supplierId }} />
        </>
      )}
    </div>
  )
}
