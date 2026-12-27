import type { Report } from '@wellspace/api'
import { Button, Dialog, Field, Notice, TextArea, TextInput } from '@wellspace/design'
import { useState } from 'react'

import { t } from '../words'
import { issueAddress, publicFacts } from './issue'

/** Everybody can read an issue. So it is written anew, and what the person wrote stays here. */
export function IssueDialog({ report, onClose }: { report: Report; onClose: () => void }) {
  const [title, setTitle] = useState('')
  const [problem, setProblem] = useState('')
  const footer = (
    <Button
      kind="primary"
      disabled={title.trim() === '' || problem.trim() === ''}
      onClick={() => {
        window.open(issueAddress(report, title.trim(), problem.trim()), '_blank', 'noopener')
        onClose()
      }}
    >
      {t('Go on to GitHub')}
    </Button>
  )
  return (
    <Dialog title={t('New issue')} closeLabel={t('Close')} onClose={onClose} footer={footer}>
      <Notice>
        {t('Everybody can read an issue. Say in your own words what is wrong, without names or quotes.')}
      </Notice>
      <Field label={t('What the person wrote stays here')}>
        <p className="report-text">{report.text}</p>
      </Field>
      <Field label={t('Problem in one sentence')}>
        <TextInput
          aria-label={t('Problem in one sentence')}
          maxLength={200}
          value={title}
          onChange={(event) => {
            setTitle(event.target.value)
          }}
        />
      </Field>
      <Field label={t('What happens, and what should happen instead?')}>
        <TextArea
          aria-label={t('What happens, and what should happen instead?')}
          rows={4}
          maxLength={2000}
          value={problem}
          onChange={(event) => {
            setProblem(event.target.value)
          }}
        />
      </Field>
      <Field label={t('This goes along')}>
        <ul className="ws-facts">
          {publicFacts(report).map((fact) => (
            <li key={fact}>{fact}</li>
          ))}
        </ul>
      </Field>
    </Dialog>
  )
}
