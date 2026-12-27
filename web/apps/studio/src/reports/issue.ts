import type { Report } from '@wellspace/api'

/** Where everybody can read what is wrong with Wellspace, and what is done about it. */
const NEW_ISSUE = 'https://github.com/lbatschelet/wellspace-platform/issues/new'

const LABELS: Partial<Record<string, string>> = { problem: 'bug', idea: 'enhancement' }

/** What may be public. Not the page: its address names the survey or the project. */
export function publicFacts({ details }: Report): string[] {
  const { page, browser, screen, language, version } = details
  return [
    `App: ${page.startsWith('/studio') ? 'studio' : 'survey'}`,
    `Browser: ${browser}`,
    `Window: ${screen}`,
    `Language: ${language}`,
    ...(version ? [`Version: ${version}`] : []),
  ]
}

/** A new issue, filled in. It is made only once somebody sends it on GitHub. */
export function issueAddress(report: Report, title: string, problem: string): string {
  const address = new URL(NEW_ISSUE)
  const facts = publicFacts(report).map((fact) => `- ${fact}`)
  address.searchParams.set('title', title)
  address.searchParams.set('body', [problem, '', ...facts].join('\n'))
  const label = LABELS[report.kind]
  if (label) address.searchParams.set('labels', label)
  return address.href
}
