import { type Report, unwrap } from '@wellspace/api'
import { Button, Card, ConfirmDialog, Empty, Segments } from '@wellspace/design'
import { useSuspenseQuery } from '@tanstack/react-query'
import { useState } from 'react'

import { api, read } from '../data'
import { ErrorNotice, formatTime, Page } from '../ui/parts'
import { useAction } from '../ui/useAction'
import { t } from '../words'
import { IssueDialog } from './IssueDialog'

const REPORT = '/api/studio/reports/{report}'
const at = (report: string) => ({ params: { path: { report } } })

/** For administrators: what people reported from the surveys and the studio. */
export function ReportsPage() {
  const { data: reports } = useSuspenseQuery(read.reports())
  const [shelf, setShelf] = useState<'open' | 'done'>('open')
  const shown = reports.filter(({ done }) => done === (shelf === 'done'))
  const count = reports.filter(({ done }) => done).length
  return (
    <Page title={t('Reports')}>
      <Segments
        label={t('Which reports')}
        options={[
          { value: 'open', label: t('To do ({count})', { count: reports.length - count }) },
          { value: 'done', label: t('Done ({count})', { count }) },
        ]}
        value={shelf}
        onChange={setShelf}
      />
      {shown.length === 0 && (
        <Empty title={t('Nothing here')}>
          {t('What people report from a survey or from the studio appears here.')}
        </Empty>
      )}
      {shown.map((report) => (
        <OneReport key={report.id} report={report} />
      ))}
    </Page>
  )
}

const kinds = (): Partial<Record<string, string>> => ({
  problem: t('Something does not work'),
  idea: t('An idea'),
})

function OneReport({ report }: { report: Report }) {
  const { id, kind, text, contact, details, created_at, done } = report
  const [open, setOpen] = useState<'issue' | 'delete' | null>(null)
  const refresh = read.reports().queryKey
  const settle = useAction(() => unwrap(api.PUT(REPORT, { ...at(id), body: { done: !done } })), { refresh })
  const remove = useAction(() => unwrap(api.DELETE(REPORT, at(id))), { refresh })
  const close = () => {
    setOpen(null)
  }
  const { page, browser, screen, language, version } = details
  return (
    <Card title={kinds()[kind] ?? t('Something else')}>
      <p className="report-text">{text}</p>
      {contact && (
        <p>
          <a href={`mailto:${contact}`}>{contact}</a>
        </p>
      )}
      <p className="hint report-text">
        {[formatTime(created_at), page, browser, screen, language, version].filter(Boolean).join(' · ')}
      </p>
      <ErrorNotice error={settle.error ?? remove.error} />
      <div className="actions">
        <Button
          size="small"
          onClick={() => {
            setOpen('issue')
          }}
        >
          {t('Make an issue of it')}
        </Button>
        <Button
          size="small"
          disabled={settle.busy}
          onClick={() => {
            settle.run(undefined)
          }}
        >
          {done ? t('Not done yet') : t('Mark as done')}
        </Button>
        <Button
          size="small"
          kind="danger"
          disabled={remove.busy}
          onClick={() => {
            setOpen('delete')
          }}
        >
          {t('Delete')}
        </Button>
      </div>
      {open === 'issue' && <IssueDialog report={report} onClose={close} />}
      {open === 'delete' && (
        <ConfirmDialog
          title={t('Delete this report?')}
          confirmLabel={t('Delete')}
          cancelLabel={t('Cancel')}
          onCancel={close}
          onConfirm={() => {
            close()
            remove.run(undefined)
          }}
        >
          {t('It is gone for good, also the address of the person.')}
        </ConfirmDialog>
      )}
    </Card>
  )
}
