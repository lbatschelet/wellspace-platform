import type { Question, Slot } from '@wellspace/api'
import { Button, Card, Switch } from '@wellspace/design'
import { LocalText, QUESTION_TYPES } from '@wellspace/questions/editors'

import { PictureUpload } from '../pictures/PictureUpload'
import { StoredPicture } from '../pictures/StoredPicture'
import { Locked } from '../ui/parts'
import { Preview } from './Preview'
import type { SectionProps } from './section'
import { t } from '../words'

const PICTURES = { Upload: PictureUpload, Stored: StoredPicture }

export interface QuestionEditorProps {
  question: Question
  /** Where it is asked. Undefined if the questionnaire that is shown does not ask it. */
  slot: Slot | undefined
  writing: SectionProps['writing']
  onChange: (question: Question) => void
  onRequired: (required: boolean) => void
  onTakeOut: () => void
  onCopy: () => void
  onDelete: () => void
}

/** Everything about one question, and beside it how participants see it. */
export function QuestionEditor(props: QuestionEditorProps) {
  const { question, slot, writing, onChange } = props
  const { Editor, name } = QUESTION_TYPES[question.type]
  const required = slot?.required ?? false
  return (
    <Card
      title={name}
      actions={
        <Locked>
          <div className="line">
            <Button size="small" onClick={props.onCopy}>
              {t('Copy question')}
            </Button>
            {slot && (
              <Button size="small" onClick={props.onTakeOut}>
                {t('Do not ask here')}
              </Button>
            )}
            <Button size="small" kind="quiet" onClick={props.onDelete}>
              {t('Delete')}
            </Button>
          </div>
        </Locked>
      }
    >
      <div className="build-edit">
        <Locked>
          <LocalText
            label={t('Question')}
            text={question.label}
            writing={writing}
            onChange={(label) => {
              onChange({ ...question, label })
            }}
          />
          <LocalText
            label={t('Hint, optional')}
            text={question.help}
            writing={writing}
            onChange={(help) => {
              onChange({ ...question, help })
            }}
          />
          <Editor question={question} onChange={onChange} writing={writing} pictures={PICTURES} />
          {slot?.kind === 'fixed' && (
            <Switch
              label={t('Required: people have to answer')}
              checked={required}
              onChange={props.onRequired}
            />
          )}
          <Switch
            label={t('About the person: asked only once, with the first spot')}
            checked={question.about_person}
            onChange={(about_person) => {
              onChange({ ...question, about_person })
            }}
          />
          <Switch
            label={t('Retired: no longer asked, answers stay')}
            checked={question.retired}
            onChange={(retired) => {
              onChange({ ...question, retired })
            }}
          />
        </Locked>
        <Preview questions={[{ question, required }]} writing={writing} />
      </div>
    </Card>
  )
}
