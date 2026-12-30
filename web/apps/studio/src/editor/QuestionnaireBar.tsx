import type { Questionnaire, SurveyDocument } from '@wellspace/api'
import { Badge, Button, Segments, Switch } from '@wellspace/design'

import { Locked } from '../ui/parts'
import { withQuestionnaire } from './document'
import { t } from '../words'

export interface QuestionnaireBarProps {
  survey: SurveyDocument
  questionnaire: Questionnaire
  onChange: (survey: SurveyDocument) => void
  onChoose: (key: string) => void
}

/** Chooses one of several questionnaires. Most surveys have only one, and show nothing here. */
export function QuestionnaireBar({ survey, questionnaire, onChange, onChoose }: QuestionnaireBarProps) {
  const { key, retired } = questionnaire
  const isDefault = survey.default_questionnaire === key
  if (isDefault && survey.questionnaires.length === 1) return null
  return (
    <>
      <Segments
        label={t('Questionnaires')}
        options={survey.questionnaires.map((entry) => ({ value: entry.key, label: entry.name || entry.key }))}
        value={key}
        onChange={onChoose}
      />
      <Locked>
        {isDefault ? (
          <div>
            <Badge>{t('Asked wherever no other one was chosen')}</Badge>
          </div>
        ) : (
          <div className="line">
            <Button
              size="small"
              onClick={() => {
                const used = withQuestionnaire(survey, { ...questionnaire, retired: false })
                onChange({ ...used, default_questionnaire: key })
              }}
            >
              {t('Make default')}
            </Button>
            <Switch
              label={t('Retired: no longer used')}
              checked={retired}
              onChange={(on) => {
                onChange(withQuestionnaire(survey, { ...questionnaire, retired: on }))
              }}
            />
          </div>
        )}
      </Locked>
    </>
  )
}
