import { useEffect, useState } from 'react'

import {
  Button,
  Choice,
  ChoiceList,
  ConfirmDialog,
  Dialog,
  Field,
  Progress,
  RatedChoice,
  scaleColour,
  Slider,
  TextArea,
  TextInput,
} from '..'
import type { Texts } from './texts'

interface Answers {
  mood: number | null
  purpose: string | null
  other: string
  influences: Record<string, number | null>
  note: string
}

const EMPTY: Answers = { mood: null, purpose: null, other: '', influences: {}, note: '' }

interface QuestionProps {
  text: Texts
  answers: Answers
  change: (part: Partial<Answers>) => void
}

function Mood({ text, answers, change, error }: QuestionProps & { error: boolean }) {
  return (
    <Field
      size="large"
      label={text.mood}
      required
      requiredLabel={text.required}
      error={error ? text.missing : undefined}
    >
      <Slider
        label={text.mood}
        min={0}
        max={100}
        step={1}
        value={answers.mood}
        onChange={(mood) => {
          change({ mood })
        }}
        low={text.low}
        high={text.high}
        scale="default"
      />
    </Field>
  )
}

function Purpose({ text, answers, change }: QuestionProps) {
  return (
    <Field size="large" label={text.purpose}>
      <ChoiceList>
        {[...text.purposes, text.other].map((purpose) => (
          <Choice
            key={purpose}
            kind="one"
            name="purpose"
            checked={answers.purpose === purpose}
            onChange={() => {
              change({ purpose })
            }}
          >
            {purpose}
          </Choice>
        ))}
      </ChoiceList>
      {answers.purpose === text.other && (
        <TextInput
          aria-label={text.other}
          placeholder={text.otherHint}
          value={answers.other}
          onChange={(event) => {
            change({ other: event.target.value })
          }}
        />
      )}
    </Field>
  )
}

function Influences({ text, answers, change }: QuestionProps) {
  const rate = (name: string, value: number | null | undefined) => {
    const others = Object.fromEntries(Object.entries(answers.influences).filter(([other]) => other !== name))
    change({ influences: value === undefined ? others : { ...others, [name]: value } })
  }
  return (
    <Field size="large" label={text.influences} help={text.influencesHelp}>
      {text.influenceOptions.map((name) => (
        <RatedChoice
          key={name}
          name="influences"
          label={name}
          checked={name in answers.influences}
          onCheck={(checked) => {
            rate(name, checked ? null : undefined)
          }}
          min={0}
          max={100}
          step={1}
          value={answers.influences[name] ?? null}
          onChange={(value) => {
            rate(name, value)
          }}
          low={text.negative}
          high={text.positive}
        />
      ))}
    </Field>
  )
}

function Note({ text, answers, change }: QuestionProps) {
  return (
    <Field size="large" label={text.note} help={text.noteHelp}>
      <TextArea
        aria-label={text.note}
        rows={4}
        value={answers.note}
        onChange={(event) => {
          change({ note: event.target.value })
        }}
      />
    </Field>
  )
}

export interface QuestionsDialogProps {
  text: Texts
  onClose: () => void
  onSave: (mood: number) => void
}

/** The four question types, one per screen. */
export function QuestionsDialog({ text, onClose, onSave }: QuestionsDialogProps) {
  const [answers, setAnswers] = useState(EMPTY)
  const [step, setStep] = useState(0)
  const [error, setError] = useState(false)
  const [leaving, setLeaving] = useState(false)
  useEffect(() => {
    const root = document.documentElement.style
    if (answers.mood !== null) {
      const colour = scaleColour('default', answers.mood / 100)
      const [r = 0, g = 0, b = 0] = [1, 3, 5].map((i) => (parseInt(colour.slice(i, i + 2), 16) / 255) ** 2.2)
      root.setProperty('--answer', colour)
      root.setProperty('--on-answer', 0.2126 * r + 0.7152 * g + 0.0722 * b > 0.18 ? '#000' : '#fff')
    }
    return () => {
      root.removeProperty('--answer')
      root.removeProperty('--on-answer')
    }
  }, [answers.mood])
  const change = (part: Partial<Answers>) => {
    setAnswers((before) => ({ ...before, ...part }))
    setError(false)
  }
  const props = { text, answers, change }
  const steps = [
    <Mood key="mood" {...props} error={error} />,
    <Purpose key="purpose" {...props} />,
    <Influences key="influences" {...props} />,
    <Note key="note" {...props} />,
  ]
  const last = step === steps.length - 1
  const next = () => {
    if (answers.mood === null) setError(true)
    else if (last) onSave(answers.mood / 100)
    else setStep(step + 1)
  }
  return (
    <Dialog
      title={text.title}
      closeLabel={text.close}
      position="beside"
      onClose={() => {
        if (answers === EMPTY) onClose()
        else setLeaving(true)
      }}
      footer={
        <>
          {step > 0 && (
            <Button
              onClick={() => {
                setStep(step - 1)
              }}
            >
              {text.back}
            </Button>
          )}
          <Button kind="primary" onClick={next}>
            {last ? text.save : text.next}
          </Button>
        </>
      }
    >
      <Progress label={text.progress(step + 1, steps.length)} value={step + 1} max={steps.length} />
      {steps[step]}
      {leaving && (
        <ConfirmDialog
          title={text.discard}
          confirmLabel={text.discardYes}
          cancelLabel={text.discardNo}
          onConfirm={onClose}
          onCancel={() => {
            setLeaving(false)
          }}
        >
          {text.discardText}
        </ConfirmDialog>
      )}
    </Dialog>
  )
}
