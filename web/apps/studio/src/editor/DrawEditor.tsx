import type { Question, Slot } from '@wellspace/api'
import { Button, Card, Choice, ChoiceList, Field, Switch, TextInput } from '@wellspace/design'

import { Locked } from '../ui/parts'
import { t } from '../words'

type Draw = Extract<Slot, { kind: 'pool' }>

export interface DrawEditorProps {
  draw: Draw
  /** Those in the draw, then those that could be. */
  questions: Question[]
  titleOf: (question: Question) => string
  onChange: (draw: Draw) => void
  onTakeOut: () => void
}

/** Everybody gets some of these questions, chosen by chance. */
export function DrawEditor({ draw, questions, titleOf, onChange, onTakeOut }: DrawEditorProps) {
  return (
    <Locked>
      <Card
        title={t('Random draw')}
        actions={
          <Button size="small" onClick={onTakeOut}>
            {t('Do not ask here')}
          </Button>
        }
      >
        <Field label={t('How many are asked')}>
          <TextInput
            type="number"
            aria-label={t('How many are asked')}
            min={1}
            max={Math.max(1, draw.questions.length)}
            value={draw.draw}
            onChange={({ target }) => {
              if (target.valueAsNumber >= 1) onChange({ ...draw, draw: target.valueAsNumber })
            }}
          />
        </Field>
        {questions.length === 0 && (
          <p>{t('Every question is already asked by itself. Take one out of the order to draw it here.')}</p>
        )}
        <ChoiceList>
          {questions.map((question) => (
            <Choice
              key={question.key}
              kind="many"
              name={`draw-${question.key}`}
              checked={draw.questions.includes(question.key)}
              onChange={(on) => {
                const rest = draw.questions.filter((key) => key !== question.key)
                onChange({ ...draw, questions: on ? [...rest, question.key] : rest })
              }}
            >
              {titleOf(question)}
            </Choice>
          ))}
        </ChoiceList>
        <Switch
          label={t('Required: people have to answer')}
          checked={draw.required}
          onChange={(required) => {
            onChange({ ...draw, required })
          }}
        />
      </Card>
    </Locked>
  )
}
