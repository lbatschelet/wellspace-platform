import type { Questionnaire, Slot, SurveyDocument } from '@wellspace/api'
import { Button, Card, SortableList } from '@wellspace/design'
import { moved } from '@wellspace/questions/editors'
import type { ReactNode } from 'react'

import { Locked, useProject } from '../ui/parts'
import { fixedSlot, nameOf, slotQuestions } from './document'
import { type InList, QuestionRow, Row } from './QuestionRow'
import { t } from '../words'

/** Draws have no name of their own; their place among the draws tells them apart. No key holds a colon. */
export function idOf(slots: readonly Slot[], slot: Slot): string {
  if (slot.kind === 'fixed') return slot.question
  return `draw:${slots.filter(({ kind }) => kind === 'pool').indexOf(slot)}`
}

interface QuestionListProps {
  survey: SurveyDocument
  questionnaire: Questionnaire
  list: InList
  onSlots: (slots: Slot[]) => void
}

interface OrderCardProps extends QuestionListProps {
  onAdd: () => void
  /** Stands above the order. */
  children: ReactNode
}

/** What one questionnaire asks, in the order in which it is asked. */
export function OrderCard({ survey, questionnaire, list, onSlots, onAdd, children }: OrderCardProps) {
  const { key, slots } = questionnaire
  const { isOwner } = useProject()
  const items = slots.map((slot, index) => {
    const id = idOf(slots, slot)
    const own = survey.questions.filter((entry) => slotQuestions(slot).includes(entry.key))
    const names = own.map((entry) => nameOf(entry.label, list.writing.defaultLanguage, entry.key))
    const name = slot.kind === 'fixed' ? names.join() : t('Random draw')
    const wrong = list.problems.some(({ where }) => where === `questionnaires.${key}.slots.${index}`)
    return {
      id,
      moveLabel: t('Move {name}, {n} of {total}', { name, n: index + 1, total: slots.length }),
      content:
        slot.kind === 'fixed' ? (
          own.map((entry) => (
            <QuestionRow
              key={entry.key}
              {...list}
              question={entry}
              required={slot.required}
              misplaced={wrong}
            />
          ))
        ) : (
          <>
            <Row
              {...{ ...list, id }}
              title={name}
              about={[
                t('{n} of {count} questions', { n: slot.draw, count: own.length }),
                slot.required && t('Required'),
              ]}
              incomplete={wrong}
            />
            <div className="build-draw">
              {own.map((entry) => (
                <QuestionRow key={entry.key} {...list} question={entry} />
              ))}
            </div>
          </>
        ),
    }
  })
  return (
    <Card title={t('Order')}>
      {children}
      <Locked>
        <div className="line">
          <Button kind="primary" size="small" icon="plus" onClick={onAdd}>
            {t('Add a question')}
          </Button>
          <Button
            size="small"
            icon="plus"
            onClick={() => {
              const draw: Slot = { kind: 'pool', questions: [], draw: 1, required: false }
              onSlots([...slots, draw])
              list.onOpen(idOf([...slots, draw], draw))
            }}
          >
            {t('Random draw')}
          </Button>
        </div>
      </Locked>
      <SortableList
        items={items}
        disabled={!isOwner}
        onMove={(from, to) => {
          onSlots(moved(slots, from, to))
        }}
      />
    </Card>
  )
}

/** Questions that another questionnaire asks, or none. */
export function LooseCard({ survey, questionnaire, list, onSlots }: QuestionListProps) {
  const { slots } = questionnaire
  const { isOwner } = useProject()
  const used = new Set(slots.flatMap(slotQuestions))
  const loose = survey.questions.filter((entry) => !used.has(entry.key))
  if (loose.length === 0) return null
  return (
    <Card title={t('Not asked here')}>
      {loose.map((entry) => (
        <div key={entry.key} className="build-loose">
          <QuestionRow {...list} question={entry} />
          {!entry.retired && (
            <Button
              size="small"
              disabled={!isOwner}
              onClick={() => {
                onSlots([...slots, fixedSlot(entry.key)])
              }}
            >
              {t('Ask here')}
            </Button>
          )}
        </div>
      ))}
    </Card>
  )
}
