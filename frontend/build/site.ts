import { readFileSync } from 'node:fs'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import type { Plugin } from 'vite'
import pages from '../src/landing/pages.json' with { type: 'json' }

const defaultOrigin = 'https://hansere.kogs.si'
const sourceHref = 'https://github.com/kogitore/hansere'

type Copy = Record<string, string>

function siteOrigin(): string {
  const configured = process.env.VITE_SITE_URL
  const raw = configured === undefined || configured.trim() === '' ? defaultOrigin : configured.trim()
  return raw.replace(/\/+$/u, '')
}

function loadCopy(file: string): Copy {
  const parsed: unknown = JSON.parse(readFileSync(file, 'utf8'))
  if (typeof parsed !== 'object' || parsed === null) return {}
  const copy: Copy = {}
  for (const [key, value] of Object.entries(parsed)) {
    if (typeof value === 'string') copy[key] = value
  }
  return copy
}

function escapeHtml(value: string): string {
  return value
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
}

function head(site: string, copy: Copy, id = 'home', path = '/'): string {
  const prefix = id === 'home' ? 'landing.meta' : `landing.page.${id}`
  const title = escapeHtml(copy[`${prefix}.title`] ?? '')
  const description = escapeHtml(copy[`${prefix}.description`] ?? '')
  return [
    `<title>${title}</title>`,
    `<meta name="description" content="${description}" />`,
    `<link rel="canonical" href="${site}${path}" />`,
    `<meta property="og:type" content="website" />`,
    `<meta property="og:url" content="${site}${path}" />`,
    `<meta property="og:title" content="${title}" />`,
    `<meta property="og:description" content="${description}" />`,
    `<meta property="og:image" content="${site}/og.png" />`,
    `<meta property="og:image:width" content="1200" />`,
    `<meta property="og:image:height" content="630" />`,
    `<meta name="twitter:card" content="summary_large_image" />`,
  ].join('')
}

function noscriptBlock(copy: Copy, heading: 'h1' | 'h2', lang?: string, id = 'home'): string {
  const langAttr = lang === undefined ? '' : ` lang="${lang}"`
  if (id !== 'home') {
    const title = escapeHtml(copy[`landing.page.${id}.title`] ?? '')
    const description = escapeHtml(copy[`landing.page.${id}.description`] ?? '')
    const links = pages.map((page) => {
      const label = escapeHtml(copy[page.id === 'home' ? 'landing.brand' : `landing.nav.${page.id}`] ?? '')
      return `<p><a href="${page.path}">${label}</a></p>`
    }).join('')
    return `<div${langAttr}><${heading}>${title}</${heading}><p>${description}</p><nav aria-label="${escapeHtml(copy['landing.nav.label'] ?? '')}">${links}</nav></div>`
  }
  const title = escapeHtml(copy['landing.hero.title'] ?? '')
  const tagline = escapeHtml(copy['landing.hero.tagline'] ?? '')
  const note = escapeHtml(copy['landing.demoNote'] ?? '')
  const login = escapeHtml(copy['landing.logIn'] ?? '')
  const source = escapeHtml(copy['landing.source.link'] ?? '')
  return `<div${langAttr}><${heading}>${title}</${heading}><p>${tagline}</p><p>${note}</p><p><a href="/login">${login}</a></p><p><a href="${sourceHref}">${source}</a></p></div>`
}

function stripGenerated(html: string): string {
  return html
    .replace(/<title>[\s\S]*?<\/title>\s*/gu, '')
    .replace(/<meta name="description"[\s\S]*?>\s*/gu, '')
    .replace(/<link rel="canonical"[\s\S]*?>\s*/gu, '')
    .replace(/<meta property="og:[^>]*>\s*/gu, '')
    .replace(/<meta name="twitter:card"[^>]*>\s*/gu, '')
    .replace(/<noscript>[\s\S]*?<\/noscript>\s*/gu, '')
}

export function sitePlugin(): Plugin {
  const root = resolve(dirname(fileURLToPath(import.meta.url)), '..')
  const en = loadCopy(resolve(root, 'src/i18n/locales/en/landing.json'))
  const zh = loadCopy(resolve(root, 'src/i18n/locales/zh-Hant/landing.json'))
  return {
    name: 'hansere-site',
    transformIndexHtml(html) {
      const site = siteOrigin()
      const stripped = stripGenerated(html)
      const withHead = stripped.replace('</head>', `${head(site, en)}</head>`)
      const block = `<noscript>${noscriptBlock(en, 'h1')}${noscriptBlock(zh, 'h2', 'zh-Hant')}</noscript>`
      return withHead.replace('<div id="root">', `${block}<div id="root">`)
    },
    generateBundle: {
      order: 'post',
      handler(_options, bundle) {
        const site = siteOrigin()
        const index = bundle['index.html']
        if (index?.type !== 'asset' || typeof index.source !== 'string') {
          throw new Error('Missing built index.html for public pages')
        }
        const stripped = stripGenerated(index.source)
        for (const { id, path } of pages.filter((page) => page.id !== 'home')) {
          const withHead = stripped.replace('</head>', `${head(site, en, id, path)}</head>`)
          const block = `<noscript>${noscriptBlock(en, 'h1', undefined, id)}${noscriptBlock(zh, 'h2', 'zh-Hant', id)}</noscript>`
          this.emitFile({
            type: 'asset',
            fileName: `${path.slice(1)}index.html`,
            source: withHead.replace('<div id="root">', `${block}<div id="root">`),
          })
        }
        this.emitFile({
          type: 'asset',
          fileName: 'robots.txt',
          source: `User-agent: *\nAllow: /\nDisallow: /api/\nSitemap: ${site}/sitemap.xml\n`,
        })
        this.emitFile({
          type: 'asset',
          fileName: 'sitemap.xml',
          source: `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${pages.map(({ path }) => `<url><loc>${site}${path}</loc></url>\n`).join('')}</urlset>\n`,
        })
      },
    },
  }
}
