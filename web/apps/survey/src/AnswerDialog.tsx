import type { GivenAnswer, Question, Survey, Text, Visit } from '@wellspace/api'
import { Button, ConfirmDialog, Dialog, Progress } from '@wellspace/design'
import { type Finished, type PointAt, QuestionField, typeOf, type Unfinished } from '@wellspace/questions'
import { useState } from 'react'

import type { Attached } from './files'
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
  pointAt: PointAt
  /** While one points at a spot, the place is in front. */
  pointing: boolean
  onSend: (answers: GivenAnswer[], files: Attached[]) => void
}

/** One screen: a question, or a part of it. */
interface Entry {
  question: Question
  required: boolean
  part: number
}

function entriesOf({ survey, visit, known }: AnswerDialogProps): Entry[] {
  return visit.shown.flatMap(({ question: key, required }) => {
    if (known.some((answer) => answer.question === key)) return []
    const question = survey.questions.find((entry) => entry.key === key)
    if (!question) return []
    const parts = typeOf(question).parts?.count(question) ?? 1
    return Array.from({ length: parts }, (_, part) => ({ question, required, part }))
  })
}

const idOf = (key: string) => `question-${key}`

type Drafts = Record<string, unknown>

/** Drawn once: some questions put their parts in a random order. */
function begin(entries: Entry[]): Drafts {
  return Object.fromEntries(entries.map(({ question }) => [question.key, typeOf(question).begin(question)]))
}

function check({ question, required, part }: Entry, drafts: Drafts): Finished | Unfinished | 'required' {
  const { finish, parts } = typeOf(question)
  const draft = drafts[question.key]
  const finished = finish(draft, question)
  if (typeof finished === 'string' || !required) return finished
  const given = parts ? parts.given(draft, question, part) : finished.state === 'answered'
  return given ? finished : 'required'
}

function errorOf(result: ReturnType<typeof check>, words: Words): string | undefined {
  if (typeof result !== 'string') return undefined
  return {
    required: words.requiredMissing,
    other_missing: words.otherText,
    photo_reading: words.photoReading,
    ranking_incomplete: words.rankingMissing,
    voice_running: words.voiceRunning,
  }[result]
}

function filesOf(entries: Entry[], drafts: Drafts): Attached[] {
  return entries.flatMap(({ question }) => {
    const type = typeOf(question)
    const files = type.files?.(drafts[question.key]) ?? []
    return files.map((file) => ({ ...file, question: question.key }))
  })
}

/** The questions about one spot, one after the other. */
export function AnswerDialog(props: AnswerDialogProps) {
  const { known, say, words, textOnly, pointAt, pointing, onCancel, onSend } = props
  const entries = entriesOf(props)
  const [step, setStep] = useState(0)
  const [begun] = useState(() => begin(entries))
  const [drafts, setDrafts] = useState(begun)
  const [checked, setChecked] = useState(false)
  const [leaving, setLeaving] = useState(false)
  const visible = entries.slice(step, step + 1)
  const firstAboutYou = entries.findIndex((entry) => entry.question.about_person)
  const last = step >= entries.length - 1

  const goOn = () => {
    const answers = new Map<string, GivenAnswer>()
    for (const entry of last ? entries : visible) {
      const { key } = entry.question
      const answer = check(entry, drafts)
      if (typeof answer === 'string') {
        setChecked(true)
        document.getElementById(idOf(key))?.scrollIntoView({ block: 'center' })
        return
      }
      answers.set(key, { question: key, ...answer })
    }
    setChecked(false)
    if (last) onSend([...answers.values(), ...known], filesOf(entries, drafts))
    else setStep(step + 1)
  }
  const goBack = () => {
    setChecked(false)
    setStep(step - 1)
  }
  const cancel = () => {
    if (drafts !== begun) setLeaving(true)
    else onCancel()
  }
  const footer = <StepButtons words={words} last={last} onNext={goOn} onBack={step > 0 ? goBack : null} />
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
        page={step}
        away={pointing}
      >
        {entries.length > 0 && <Progress label={progress} value={step + 1} max={entries.length} />}
        {visible.map((entry) => (
          <div key={step} id={idOf(entry.question.key)}>
            {step === firstAboutYou && <AboutYou words={words} />}
            <QuestionField
              question={entry.question}
              part={entry.part}
              required={entry.required}
              requiredLabel={words.required}
              error={checked ? errorOf(check(entry, drafts), words) : undefined}
              value={drafts[entry.question.key]}
              onChange={(value) => {
                // Photos arrive later than the click, when other answers may have changed.
                setDrafts((now) => ({ ...now, [entry.question.key]: value }))
              }}
              {...{ say, words, textOnly, pointAt }}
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
