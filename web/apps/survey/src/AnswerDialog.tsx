import type { GivenAnswer, Question, Survey, Text, Visit } from '@wellspace/api'
import { Button, ConfirmDialog, Dialog, Progress } from '@wellspace/design'
import { type Finished, QuestionField, typeOf, type Unfinished } from '@wellspace/questions'
import { useState } from 'react'

import type { Attached } from './files'
import { markerScale } from './markers'
import type { Words } from './words'

export interface AnswerDialogProps {
  survey: Survey
  visit: Visit
  /** What the person said about themselves at an earlier spot. It is not asked again. */
  known: GivenAnswer[]
  say: (text: Text) => string
  words: Words
  onCancel: () => void
  /** On a shared tablet, where nothing may remain. */
  textOnly: boolean
  onSend: (answers: GivenAnswer[], files: Attached[]) => void
}

interface Entry {
  question: Question
  required: boolean
}

function entriesOf({ survey, visit, known }: AnswerDialogProps): Entry[] {
  return visit.shown.flatMap(({ question: key, required }) => {
    if (known.some((answer) => answer.question === key)) return []
    const question = survey.questions.find((entry) => entry.key === key)
    return question ? [{ question, required }] : []
  })
}

const idOf = (key: string) => `question-${key}`

type Drafts = Record<string, unknown>

function check({ question, required }: Entry, drafts: Drafts): Finished | Unfinished | 'required' {
  const type = typeOf(question)
  const finished = type.finish(drafts[question.key] ?? type.empty, question)
  return typeof finished !== 'string' && required && finished.state !== 'answered' ? 'required' : finished
}

function errorOf(result: ReturnType<typeof check>, words: Words): string | undefined {
  if (result === 'required') return words.requiredMissing
  if (result === 'photo_reading') return words.photoReading
  if (result === 'voice_running') return words.voiceRunning
  return result === 'other_missing' ? words.otherText : undefined
}

function filesOf(entries: Entry[], drafts: Drafts): Attached[] {
  return entries.flatMap(({ question }) => {
    const type = typeOf(question)
    const files = type.files?.(drafts[question.key] ?? type.empty) ?? []
    return files.map((file) => ({ ...file, question: question.key }))
  })
}

/** The questions about one spot: all on one page, or one after the other. */
export function AnswerDialog(props: AnswerDialogProps) {
  const { survey, visit, known, say, words, textOnly, onCancel, onSend } = props
  const entries = entriesOf(props)
  const stepwise = visit.display === 'step'
  const [step, setStep] = useState(0)
  const [drafts, setDrafts] = useState<Drafts>({})
  const [checked, setChecked] = useState(false)
  const [leaving, setLeaving] = useState(false)
  const visible = stepwise ? entries.slice(step, step + 1) : entries
  const firstAboutYou = visible.findIndex((entry) => entry.question.about_person)
  const last = !stepwise || step === entries.length - 1

  const goOn = () => {
    const answers: GivenAnswer[] = []
    for (const entry of last ? entries : visible) {
      const { key } = entry.question
      const answer = check(entry, drafts)
      if (typeof answer === 'string') {
        setChecked(true)
        document.getElementById(idOf(key))?.scrollIntoView({ block: 'center' })
        return
      }
      answers.push({ question: key, ...answer })
    }
    setChecked(false)
    if (last) onSend([...answers, ...known], filesOf(entries, drafts))
    else setStep(step + 1)
  }
  const cancel = () => {
    if (Object.keys(drafts).length > 0) setLeaving(true)
    else onCancel()
  }
  const footer = (
    <StepButtons
      words={words}
      last={last}
      onNext={goOn}
      onBack={
        stepwise && step > 0
          ? () => {
              setChecked(false)
              setStep(step - 1)
            }
          : null
      }
    />
  )
  const progress = words.questionOf
    .replace('{n}', String(step + 1))
    .replace('{total}', String(entries.length))
  return (
    <>
      <Dialog
        title={words.mySpot}
        closeLabel={words.close}
        onClose={cancel}
        position="beside"
        footer={footer}
      >
        {stepwise && <Progress label={progress} value={step + 1} max={entries.length} />}
        {visible.map((entry, index) => (
          <div key={entry.question.key} id={idOf(entry.question.key)}>
            {index === firstAboutYou && <AboutYou words={words} />}
            <QuestionField
              question={entry.question}
              required={entry.required}
              requiredLabel={words.required}
              error={checked ? errorOf(check(entry, drafts), words) : undefined}
              value={drafts[entry.question.key] ?? typeOf(entry.question).empty}
              onChange={(value) => {
                // Photos arrive later than the click, when other answers may have changed.
                setDrafts((now) => ({ ...now, [entry.question.key]: value }))
              }}
              {...{ say, words, textOnly }}
              scale={entry.question.key === markerScale(survey)?.question.key ? survey.palette : undefined}
            />
          </div>
        ))}
      </Dialog>
      {leaving && (
        <DiscardDialog
          words={words}
          onDiscard={onCancel}
          onKeep={() => {
            setLeaving(false)
          }}
        />
      )}
    </>
  )
}

function AboutYou({ words }: { words: Words }) {
  return (
    <div className="about-you">
      <h3>{words.aboutYou}</h3>
      <p>{words.aboutYouText}</p>
    </div>
  )
}

interface DiscardDialogProps {
  words: Words
  onDiscard: () => void
  onKeep: () => void
}

function DiscardDialog({ words, onDiscard, onKeep }: DiscardDialogProps) {
  return (
    <ConfirmDialog
      title={words.discardTitle}
      confirmLabel={words.discard}
      cancelLabel={words.keep}
      onConfirm={onDiscard}
      onCancel={onKeep}
    >
      {words.discardText}
    </ConfirmDialog>
  )
}

interface StepButtonsProps {
  words: Words
  last: boolean
  onNext: () => void
  /** Null where there is nothing to go back to. */
  onBack: (() => void) | null
}

function StepButtons({ words, last, onNext, onBack }: StepButtonsProps) {
  return (
    <>
      {onBack && (
        <Button icon="arrowLeft" onClick={onBack}>
          {words.back}
        </Button>
      )}
      <Button kind="primary" onClick={onNext}>
        {last ? words.save : words.next}
      </Button>
    </>
  )
}
