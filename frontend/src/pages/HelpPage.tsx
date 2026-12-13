import { Fragment } from 'react'
import { PageHeader } from '../components/PageHeader.tsx'
import { useI18n } from '../i18n/I18nProvider.tsx'
import { helpParts, helpTerms } from './helpGlossary.ts'

export function HelpPage() {
  const { t } = useI18n()
  return (
    <div className="page-stack">
      <PageHeader title={t('help.title')} />
      <p>{t('help.intro')}</p>
      <section className="section-block glossary-section">
        <h2>{t('help.glossary.title')}</h2>
        <p>{t('help.glossary.intro')}</p>
        {helpTerms.map((term) => (
          <article key={term.id} className="glossary-term">
            <h3>{t(term.name)}</h3>
            {term.status === 'pending' ? (
              <>
                <span className="badge">{t('help.glossary.pending')}</span>
                <p className="muted">{t('help.glossary.pendingNote')}</p>
              </>
            ) : null}
            <dl className="glossary-parts">
              {helpParts.map((part) => (
                <Fragment key={part.id}>
                  <dt className="muted">{t(part.label)}</dt>
                  <dd>{t(term[part.id])}</dd>
                </Fragment>
              ))}
              <dt className="muted">{t('help.glossary.fields')}</dt>
              <dd>
                {term.fields.map((field) => (
                  <code key={field}>{field}</code>
                ))}
              </dd>
            </dl>
          </article>
        ))}
      </section>
    </div>
  )
}
