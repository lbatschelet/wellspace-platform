import type { Question, Questionnaire, Slot, SurveyDocument } from '@wellspace/api'
import {
  Badge,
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
import { nameOf, newQuestionnaire, replaced, slotQuestions } from './document'
import { Preview } from './Preview'
import type { SectionProps } from './section'
import { t } from '../words'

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
      <Card title={t('New questionnaire')}>
        <p>{t('Use a second one if some stations should ask other questions.')}</p>
        <NameForm
          label={t('Name, for you only')}
          button={t('Create questionnaire')}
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
  const shown = slots
    .flatMap((slot) =>
      (slot.kind === 'pool' ? slot.questions.slice(0, slot.draw) : [slot.question])
        .flatMap((question) => find(question) ?? [])
        .map((question) => ({ question, required: slot.required })),
    )
    // The server puts them last too.
    .sort((a, b) => Number(a.question.about_person) - Number(b.question.about_person))
  return (
    <Card
      title={questionnaire.name || key}
      actions={
        isDefault ? (
          <span>{t('Default')}</span>
        ) : (
          <Button size="small" onClick={onDefault}>
            {t('Make default')}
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
            label={t('One question per screen')}
            checked={display === 'step'}
            onChange={(on) => {
              onChange({ ...questionnaire, display: on ? 'step' : 'scroll' })
            }}
          />
          {!isDefault && (
            <Switch
              label={t('Retired: no longer used')}
              checked={retired}
              onChange={(on) => {
                onChange({ ...questionnaire, retired: on })
              }}
            />
          )}
        </div>
        <Preview questions={shown} writing={writing} />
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
  const titleOf = (question: Question) => nameOf(question.label, language, question.key)
  const items = slots.map((slot, index) => {
    const own = survey.questions.filter((question) => slotQuestions(slot).includes(question.key))
    const name =
      slot.kind === 'fixed'
        ? own.map(titleOf).join()
        : t('Random draw from {count} questions', { count: own.length })
    const change = (changed: Slot) => {
      onChange(slots.map((other, position) => (position === index ? changed : other)))
    }
    return {
      // Pools have no name of their own; their place among the pools tells them apart.
      id:
        slot.kind === 'fixed'
          ? slot.question
          : `pool-${slots.slice(0, index).filter((s) => s.kind === 'pool').length}`,
      moveLabel: t('Move {name}, {n} of {total}', { name, n: index + 1, total: slots.length }),
      content: (
        <div className="slot">
          <div className="line">
            <span className="line-main">{name}</span>
            {own.some((question) => question.about_person) && <Badge>{t('About the person')}</Badge>}
            <Switch
              label={t('Required')}
              checked={slot.required}
              onChange={(required) => {
                change({ ...slot, required })
              }}
            />
            <IconButton
              icon="close"
              kind="quiet"
              size="small"
              label={t('Take out {name}', { name })}
              onClick={() => {
                onChange(slots.filter((_, position) => position !== index))
              }}
            />
          </div>
          {slot.kind === 'pool' && (
            <PoolEditor slot={slot} questions={[...own, ...free]} titleOf={titleOf} onChange={change} />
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
          aria-label={t('Add a question')}
          value=""
          onChange={(event) => {
            onChange([...slots, { kind: 'fixed', question: event.target.value, required: false }])
          }}
        >
          <option value="">{t('Add a question …')}</option>
          {free.map((question) => (
            <option key={question.key} value={question.key}>
              {titleOf(question)}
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
          {t('Add a random draw')}
        </Button>
      </div>
    </>
  )
}

interface PoolEditorProps {
  slot: Extract<Slot, { kind: 'pool' }>
  questions: Question[]
  titleOf: (question: Question) => string
  onChange: (slot: Slot) => void
}

function PoolEditor({ slot, questions, titleOf, onChange }: PoolEditorProps) {
  return (
    <>
      <Field label={t('How many are asked')}>
        <TextInput
          type="number"
          aria-label={t('How many are asked')}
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
            {titleOf(question)}
          </Choice>
        ))}
      </ChoiceList>
    </>
  )
}
