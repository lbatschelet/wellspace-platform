import type { Slot } from '@wellspace/api'
import { Button, Dialog } from '@wellspace/design'
import { useState } from 'react'

import { Locked, NameForm } from '../ui/parts'
import { keysOf, newQuestionnaire, questionnaireOf, withQuestion, withQuestionnaire } from './document'
import { NewQuestion } from './NewQuestion'
import { Opened, openIn } from './Opened'
import { LooseCard, OrderCard } from './QuestionList'
import { QuestionnaireBar } from './QuestionnaireBar'
import type { QuestionsProps } from './section'
import { t } from '../words'

/** The questions in the order in which they are asked, and beside it the one that is open. */
export function QuestionsSection(props: QuestionsProps) {
  const { survey, onChange, writing, problems, open, onOpen } = props
  const [adding, setAdding] = useState<'question' | 'questionnaire' | null>(null)
  const questionnaire = questionnaireOf(survey, props.questionnaire)
  const setSlots = (changed: Slot[]) => {
    onChange(withQuestionnaire(survey, { ...questionnaire, slots: changed }))
  }
  const choose = (key: string) => {
    props.onQuestionnaire(key)
    onOpen(null)
  }
  const close = () => {
    setAdding(null)
  }
  const parts = {
    ...{ survey, questionnaire, onSlots: setSlots },
    list: { ...{ problems, writing, onOpen }, current: openIn(props, questionnaire).id },
  }
  return (
    <div className="build" data-open={open !== null}>
      <div className="stack build-list">
        <OrderCard
          {...parts}
          onAdd={() => {
            setAdding('question')
          }}
        >
          <QuestionnaireBar {...{ survey, onChange, questionnaire }} onChoose={choose} />
        </OrderCard>
        <LooseCard {...parts} />
        <Locked>
          <div>
            <Button
              size="small"
              kind="quiet"
              icon="plus"
              onClick={() => {
                setAdding('questionnaire')
              }}
            >
              {t('Another questionnaire for some stations')}
            </Button>
          </div>
        </Locked>
      </div>
      <div className="stack build-open">
        <div className="build-back">
          <Button
            size="small"
            onClick={() => {
              onOpen(null)
            }}
          >
            {t('Back to the order')}
          </Button>
        </div>
        <Opened {...props} asking={questionnaire} onSlots={setSlots} />
      </div>
      {adding === 'question' && (
        <NewQuestion
          taken={keysOf(survey.questions)}
          language={writing.defaultLanguage}
          onClose={close}
          onAdd={(question) => {
            onChange(withQuestion(survey, question, questionnaire.key))
            onOpen(question.key)
            close()
          }}
        />
      )}
      {adding === 'questionnaire' && (
        <Dialog title={t('New questionnaire')} closeLabel={t('Close')} onClose={close}>
          <p>{t('Use a second one if some stations should ask other questions.')}</p>
          <NameForm
            label={t('Name, for you only')}
            button={t('Create questionnaire')}
            busy={false}
            onSubmit={(name) => {
              const made = newQuestionnaire(survey, name)
              onChange(withQuestionnaire(survey, made))
              choose(made.key)
              close()
            }}
          />
        </Dialog>
      )}
    </div>
  )
}
