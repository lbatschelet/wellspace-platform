import { type Api, ApiError, unwrap } from '@wellspace/api'
import { Button, Choice, ChoiceList, Field, Notice, TextArea, TextInput } from '@wellspace/design'
import { useState } from 'react'

import { type Details, useDetails } from './details'
import { NOTHING, type Written } from './written'

export type ReportWords = Record<
  | 'failed'
  | 'reportContact'
  | 'reportDetails'
  | 'reportHelp'
  | 'reportIdea'
  | 'reportKind'
  | 'reportOther'
  | 'reportProblem'
  | 'reportSend'
  | 'reportText'
  | 'reportThanks'
  | 'reportTooMany'
  | 'reportWho',
  string
>

export interface ReportFormProps {
  api: Api
  words: ReportWords
  language: string
  /** Where the person was when they wanted to report something. */
  page: string
  written: Written
  onWrite: (written: Written) => void
}

/** For a problem or an idea. Says who reads it and what goes with it before it is sent. */
export function ReportForm({ api, words, language, page, written, onWrite }: ReportFormProps) {
  const details = useDetails(page, language)
  const [state, setState] = useState<'writing' | 'sending' | 'sent'>('writing')
  const [error, setError] = useState<string | null>(null)
  const send = async () => {
    setState('sending')
    setError(null)
    try {
      await unwrap(api.POST('/api/reports', { body: { ...written, details } }))
      setState('sent')
      onWrite(NOTHING)
    } catch (problem) {
      setState('writing')
      const tooMany = problem instanceof ApiError && problem.status === 429
      setError(tooMany ? words.reportTooMany : words.failed)
    }
  }
  if (state === 'sent') return <Notice kind="success">{words.reportThanks}</Notice>
  return (
    <form
      className="ws-form"
      onSubmit={(event) => {
        event.preventDefault()
        void send()
      }}
    >
      <p>{words.reportWho}</p>
      <fieldset className="ws-form" disabled={state === 'sending'}>
        <Fields {...{ words, written, onWrite }} />
      </fieldset>
      <Sent words={words} details={details} />
      {error && <Notice kind="error">{error}</Notice>}
      <Button type="submit" kind="primary" disabled={state === 'sending' || written.text.trim() === ''}>
        {words.reportSend}
      </Button>
    </form>
  )
}

type FieldsProps = Pick<ReportFormProps, 'words' | 'written' | 'onWrite'>

function Fields({ words, written, onWrite }: FieldsProps) {
  const kinds = [
    ['problem', words.reportProblem],
    ['idea', words.reportIdea],
    ['other', words.reportOther],
  ] as const
  return (
    <>
      <Field label={words.reportKind}>
        <ChoiceList>
          {kinds.map(([kind, label]) => (
            <Choice
              key={kind}
              kind="one"
              name="report-kind"
              checked={written.kind === kind}
              onChange={() => {
                onWrite({ ...written, kind })
              }}
            >
              {label}
            </Choice>
          ))}
        </ChoiceList>
      </Field>
      <Field label={words.reportText} help={written.kind === 'problem' ? words.reportHelp : undefined}>
        <TextArea
          aria-label={words.reportText}
          rows={5}
          maxLength={5000}
          value={written.text}
          onChange={(event) => {
            onWrite({ ...written, text: event.target.value })
          }}
        />
      </Field>
      <Field label={words.reportContact}>
        <TextInput
          aria-label={words.reportContact}
          type="email"
          autoComplete="email"
          maxLength={200}
          value={written.contact}
          onChange={(event) => {
            onWrite({ ...written, contact: event.target.value })
          }}
        />
      </Field>
      {/* Nobody sees this one. Programs that fill in every field give themselves away. */}
      <div hidden>
        <input
          name="website"
          aria-label="Website"
          tabIndex={-1}
          autoComplete="off"
          value={written.website}
          onChange={(event) => {
            onWrite({ ...written, website: event.target.value })
          }}
        />
      </div>
    </>
  )
}

function Sent({ words, details }: { words: ReportWords; details: Details }) {
  const { page, browser, screen, language, version } = details
  const known = [page, browser, screen, language, version && `Wellspace ${version}`]
  return (
    <Field label={words.reportDetails}>
      <ul className="ws-facts">
        {known.filter(Boolean).map((fact) => (
          <li key={fact}>{fact}</li>
        ))}
      </ul>
    </Field>
  )
}
