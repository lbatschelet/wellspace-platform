import type { Question, Questionnaire, Slot, SurveyDocument } from '@wellspace/api'
import {
  Button,
  Card,
  Choice,
  ChoiceList,
  Field,
  IconButton,
  Select,
  SortableList,
  Switch,
  TextInput,
} from '@wellspace/design'
import { moved } from '@wellspace/questions/editors'

import { NameForm } from '../ui/parts'
import { newQuestionnaire, replaced, slotQuestions } from './document'
import { Preview } from './Preview'
import type { SectionProps } from './SurveyPage'

export function QuestionnairesSection({ survey, onChange, writing }: SectionProps) {
  return (
    <>
      {survey.questionnaires.map((entry) => (
        <QuestionnaireCard
          key={entry.key}
          {...{ survey, writing }}
          questionnaire={entry}
          onDefault={() => {
            onChange({ ...survey, default_questionnaire: entry.key })
          }}
          onChange={(changed) => {
            onChange({ ...survey, questionnaires: replaced(survey.questionnaires, changed) })
          }}
        />
      ))}
      <Card title="New questionnaire">
        <p>Use a second one if some stations should ask other questions.</p>
        <NameForm
          label="Name, for you only"
          button="Create questionnaire"
          busy={false}
          onSubmit={(name) => {
            onChange({
              ...survey,
              questionnaires: [...survey.questionnaires, newQuestionnaire(survey, name)],
            })
          }}
        />
      </Card>
    </>
  )
}

interface QuestionnaireCardProps {
  survey: SurveyDocument
  questionnaire: Questionnaire
  writing: SectionProps['writing']
  onChange: (questionnaire: Questionnaire) => void
  onDefault: () => void
}

function QuestionnaireCard({ survey, questionnaire, writing, onChange, onDefault }: QuestionnaireCardProps) {
  const { slots, display, retired, key } = questionnaire
  const isDefault = survey.default_questionnaire === key
  const find = (question: string) => survey.questions.find((entry) => entry.key === question)
  const shown = slots.flatMap((slot) =>
    slotQuestions(slot)
      .slice(0, slot.kind === 'pool' ? slot.draw : 1)
      .flatMap((question) => find(question) ?? [])
      .map((question) => ({ question, required: slot.required })),
  )
  return (
    <Card
      title={questionnaire.name || key}
      actions={
        isDefault ? (
          <span>Default</span>
        ) : (
          <Button size="small" onClick={onDefault}>
            Make default
          </Button>
        )
      }
    >
      <div className="with-preview">
        <div className="stack">
          <SlotList
            survey={survey}
            slots={slots}
            language={writing.defaultLanguage}
            onChange={(changed) => {
              onChange({ ...questionnaire, slots: changed })
            }}
          />
          <Switch
            label="One question per screen"
            checked={display === 'step'}
            onChange={(on) => {
              onChange({ ...questionnaire, display: on ? 'step' : 'scroll' })
            }}
          />
          {!isDefault && (
            <Switch
              label="Retired: no longer used"
              checked={retired}
              onChange={(on) => {
                onChange({ ...questionnaire, retired: on })
              }}
            />
          )}
        </div>
        <section className="preview" aria-label="Preview">
          <Preview questions={shown} writing={writing} />
        </section>
      </div>
    </Card>
  )
}

interface SlotListProps {
  survey: SurveyDocument
  slots: Slot[]
  language: string
  onChange: (slots: Slot[]) => void
}

function SlotList({ survey, slots, language, onChange }: SlotListProps) {
  const used = new Set(slots.flatMap(slotQuestions))
  const free = survey.questions.filter((question) => !question.retired && !used.has(question.key))
  const nameOf = (question: Question) => question.label[language] ?? question.key
  const items = slots.map((slot, index) => {
    const own = survey.questions.filter((question) => slotQuestions(slot).includes(question.key))
    const name = slot.kind === 'fixed' ? own.map(nameOf).join() : `Random draw from ${own.length} questions`
    const change = (changed: Slot) => {
      onChange(slots.map((other, position) => (position === index ? changed : other)))
    }
    return {
      // Pools have no name of their own; their place among the pools tells them apart.
      id:
        slot.kind === 'fixed'
          ? slot.question
          : `pool-${slots.slice(0, index).filter((s) => s.kind === 'pool').length}`,
      moveLabel: `Move ${name}, ${index + 1} of ${slots.length}`,
      content: (
        <div className="slot">
          <div className="line">
            <span className="line-main">{name}</span>
            <Switch
              label="Required"
              checked={slot.required}
              onChange={(required) => {
                change({ ...slot, required })
              }}
            />
            <IconButton
              icon="close"
              kind="quiet"
              size="small"
              label={`Take out ${name}`}
              onClick={() => {
                onChange(slots.filter((_, position) => position !== index))
              }}
            />
          </div>
          {slot.kind === 'pool' && (
            <PoolEditor slot={slot} questions={[...own, ...free]} nameOf={nameOf} onChange={change} />
          )}
        </div>
      ),
    }
  })
  return (
    <>
      <SortableList
        items={items}
        onMove={(from, to) => {
          onChange(moved(slots, from, to))
        }}
      />
      {free.length > 0 && (
        <Select
          aria-label="Add a question"
          value=""
          onChange={(event) => {
            onChange([...slots, { kind: 'fixed', question: event.target.value, required: false }])
          }}
        >
          <option value="">Add a question …</option>
          {free.map((question) => (
            <option key={question.key} value={question.key}>
              {nameOf(question)}
            </option>
          ))}
        </Select>
      )}
      <div>
        <Button
          size="small"
          icon="plus"
          onClick={() => {
            onChange([...slots, { kind: 'pool', questions: [], draw: 1, required: false }])
          }}
        >
          Add a random draw
        </Button>
      </div>
    </>
  )
}

interface PoolEditorProps {
  slot: Extract<Slot, { kind: 'pool' }>
  questions: Question[]
  nameOf: (question: Question) => string
  onChange: (slot: Slot) => void
}

function PoolEditor({ slot, questions, nameOf, onChange }: PoolEditorProps) {
  return (
    <>
      <Field label="How many are asked">
        <TextInput
          type="number"
          aria-label="How many are asked"
          min={1}
          max={Math.max(1, slot.questions.length)}
          value={slot.draw}
          onChange={({ target }) => {
            if (target.valueAsNumber >= 1) onChange({ ...slot, draw: target.valueAsNumber })
          }}
        />
      </Field>
      <ChoiceList>
        {questions.map((question) => (
          <Choice
            key={question.key}
            kind="many"
            name={`pool-${question.key}`}
            checked={slot.questions.includes(question.key)}
            onChange={(on) => {
              const rest = slot.questions.filter((key) => key !== question.key)
              onChange({ ...slot, questions: on ? [...rest, question.key] : rest })
            }}
          >
            {nameOf(question)}
          </Choice>
        ))}
      </ChoiceList>
    </>
  )
}
