import type { OthersAnswer, Survey, Text } from '@wellspace/api'
import { Button, ConfirmDialog, Dialog, Notice, Prose } from '@wellspace/design'
import { ReportForm, type ReportFormProps } from '@wellspace/report'
import { type ReactNode, useState } from 'react'

import { AnswerSummary } from './AnswerSummary'
import type { Sent } from './outbox'
import type { Words } from './words'

interface Shared {
  survey: Survey
  words: Words
  say: (text: Text) => string
}

export function InfoDialog({
  survey,
  words,
  say,
  links,
  onClose,
  onReport,
}: Shared & { links: boolean; onClose: () => void; onReport: () => void }) {
  const footer = (
    <Button kind="primary" onClick={onClose}>
      {words.start}
    </Button>
  )
  return (
    <Dialog title={say(survey.title)} closeLabel={words.close} onClose={onClose} footer={footer}>
      <Prose text={say(survey.info)} links={links} />
      {survey.logos.length > 0 && (
        <div className="logos">
          {survey.logos.map(({ url, name }) => (
            <img key={url} src={url} alt={say(name)} />
          ))}
        </div>
      )}
      <p>
        <Button size="small" onClick={onReport}>
          {words.report}
        </Button>
      </p>
    </Dialog>
  )
}

export interface ReportDialogProps extends Pick<ReportFormProps, 'api' | 'written' | 'onWrite'> {
  words: Words
  language: string
  onClose: () => void
}

export function ReportDialog({ words, onClose, ...form }: ReportDialogProps) {
  return (
    <Dialog title={words.report} closeLabel={words.close} onClose={onClose}>
      <ReportForm {...form} words={words} page={window.location.pathname} />
    </Dialog>
  )
}

export interface ConsentDialogProps extends Shared {
  onAgree: () => void
  onCancel: () => void
}

export function ConsentDialog({ survey, words, say, onAgree, onCancel }: ConsentDialogProps) {
  const footer = (
    <>
      <Button onClick={onCancel}>{words.cancel}</Button>
      <Button kind="primary" onClick={onAgree}>
        {words.consentButton}
      </Button>
    </>
  )
  return (
    <Dialog title={words.consentTitle} closeLabel={words.close} onClose={onCancel} footer={footer}>
      <Prose text={say(survey.consent)} links={false} />
    </Dialog>
  )
}

export interface DoneDialogProps {
  words: Words
  /** What became of the answer. */
  children: ReactNode
  onAnother: () => void
  onDone: () => void
  /** Only where a device goes from person to person. */
  onNextPerson: (() => void) | undefined
}

export function DoneDialog({ words, children, onAnother, onDone, onNextPerson }: DoneDialogProps) {
  const footer = (
    <>
      <Button onClick={onNextPerson ?? onDone}>{onNextPerson ? words.nextPerson : words.done}</Button>
      <Button kind="primary" onClick={onAnother}>
        {words.another}
      </Button>
    </>
  )
  return (
    <Dialog title={words.thanks} closeLabel={words.close} onClose={onDone} footer={footer}>
      <p>{children}</p>
    </Dialog>
  )
}

export interface ReadDialogProps extends Shared {
  own: Sent | undefined
  other: OthersAnswer | undefined
  onClose: () => void
  onWithdraw: (own: Sent) => Promise<void>
}

function answersOf(own: Sent | undefined, other: OthersAnswer | undefined): Record<string, unknown> {
  if (!own) return other?.answers ?? {}
  return Object.fromEntries(own.body.answers.map((answer) => [answer.question, answer.value]))
}

/** One answer to read. One's own can be taken back here. */
export function ReadDialog({ survey, words, say, own, other, onClose, onWithdraw }: ReadDialogProps) {
  const [asking, setAsking] = useState(false)
  const [failed, setFailed] = useState(false)
  const footer = own && (
    <Button
      kind="danger"
      onClick={() => {
        setAsking(true)
      }}
    >
      {words.takeBack}
    </Button>
  )
  return (
    <>
      <Dialog
        title={own ? words.mySpot : words.otherSpot}
        closeLabel={words.close}
        position="beside"
        {...{ onClose, footer }}
      >
        {failed && <Notice kind="error">{words.failed}</Notice>}
        <AnswerSummary survey={survey} answers={answersOf(own, other)} say={say} />
      </Dialog>
      {own && asking && (
        <ConfirmDialog
          title={words.takeBack}
          confirmLabel={words.takeBack}
          cancelLabel={words.cancel}
          onCancel={() => {
            setAsking(false)
          }}
          onConfirm={() => {
            setAsking(false)
            onWithdraw(own).catch(() => {
              setFailed(true)
            })
          }}
        >
          {words.takeBackText}
        </ConfirmDialog>
      )}
    </>
  )
}
