import type { Question } from '@wellspace/api'
import { Badge, Button, Card, Dialog, Empty, Switch } from '@wellspace/design'
import { LocalText, QUESTION_TYPES, toKey } from '@wellspace/questions/editors'
import { useState } from 'react'

import { NameForm } from '../ui/parts'
import { keysOf, replaced, withoutQuestion, withQuestion } from './document'
import { Preview } from './Preview'
import type { SectionProps } from './SurveyPage'

type Type = Question['type']

/** The project's questions. A questionnaire decides which of them are asked where. */
export function QuestionsSection({ survey, onChange, writing }: SectionProps) {
  const [open, setOpen] = useState<string | null>(null)
  const [type, setType] = useState<Type | null>(null)
  const question = survey.questions.find((entry) => entry.key === open)
  const nameOf = (entry: Question) => entry.label[writing.defaultLanguage] ?? entry.key

  const add = (chosen: Type, label: string) => {
    const key = toKey(label, keysOf(survey.questions))
    onChange(withQuestion(survey, QUESTION_TYPES[chosen].create(key, { [writing.defaultLanguage]: label })))
    setType(null)
    setOpen(key)
  }
  return (
    <>
      <Card title="Questions">
        {survey.questions.length === 0 && (
          <Empty title="No questions yet">Choose a type below to write the first one.</Empty>
        )}
        {survey.questions.map((entry) => (
          <div key={entry.key} className="line">
            <button
              type="button"
              className="line-main"
              onClick={() => {
                setOpen(entry.key)
              }}
            >
              {nameOf(entry)}
            </button>
            <Badge>{QUESTION_TYPES[entry.type].name}</Badge>
            {entry.retired && <Badge kind="warning">Retired</Badge>}
          </div>
        ))}
      </Card>
      <Card title="New question">
        <div className="cards">
          {(Object.keys(QUESTION_TYPES) as Type[]).map((entry) => (
            <Button
              key={entry}
              icon="plus"
              title={QUESTION_TYPES[entry].about}
              onClick={() => {
                setType(entry)
              }}
            >
              {QUESTION_TYPES[entry].name}
            </Button>
          ))}
        </div>
      </Card>
      {type && (
        <Dialog
          title={`New question: ${QUESTION_TYPES[type].name}`}
          closeLabel="Close"
          onClose={() => {
            setType(null)
          }}
        >
          <p>{QUESTION_TYPES[type].about}.</p>
          <NameForm
            label="Question"
            button="Add question"
            busy={false}
            onSubmit={(label) => {
              add(type, label)
            }}
          />
        </Dialog>
      )}
      {question && (
        <QuestionDialog
          question={question}
          writing={writing}
          title={nameOf(question)}
          onChange={(changed) => {
            onChange({ ...survey, questions: replaced(survey.questions, changed) })
          }}
          onDelete={() => {
            onChange(withoutQuestion(survey, question.key))
            setOpen(null)
          }}
          onClose={() => {
            setOpen(null)
          }}
        />
      )}
    </>
  )
}

interface QuestionDialogProps {
  question: Question
  title: string
  writing: SectionProps['writing']
  onChange: (question: Question) => void
  onDelete: () => void
  onClose: () => void
}

function QuestionDialog({ question, title, writing, onChange, onDelete, onClose }: QuestionDialogProps) {
  const { Editor } = QUESTION_TYPES[question.type]
  const footer = (
    <>
      <Button kind="danger" onClick={onDelete}>
        Delete
      </Button>
      <Button kind="primary" onClick={onClose}>
        Done
      </Button>
    </>
  )
  return (
    <Dialog title={title} closeLabel="Close" onClose={onClose} footer={footer}>
      <LocalText
        label="Question"
        text={question.label}
        writing={writing}
        onChange={(label) => {
          onChange({ ...question, label })
        }}
      />
      <LocalText
        label="Hint, optional"
        text={question.help}
        writing={writing}
        onChange={(help) => {
          onChange({ ...question, help })
        }}
      />
      <Editor question={question} onChange={onChange} writing={writing} />
      <Switch
        label="Retired: no longer asked, answers stay"
        checked={question.retired}
        onChange={(retired) => {
          onChange({ ...question, retired })
        }}
      />
      <Card title="Preview">
        <Preview questions={[{ question, required: false }]} writing={writing} />
      </Card>
    </Dialog>
  )
}
