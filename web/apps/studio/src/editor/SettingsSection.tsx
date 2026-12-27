import type { SurveyDocument } from '@wellspace/api'
import { Card, Choice, ChoiceList, Field, Notice, Scale, scalesFor, Select, Switch } from '@wellspace/design'
import { scaleOf } from '@wellspace/questions'
import { Link } from 'react-router'

import { useProject } from '../ui/parts'
import { nameOf } from './document'
import { FloorsCard } from './FloorsCard'
import type { SectionProps } from './section'
import { usePlaces } from './usePlaces'
import { t } from '../words'

const PALETTES: Record<SurveyDocument['palette'], string> = {
  default: t('Red to blue'),
  brownTeal: t('Brown to teal'),
  purpleGreen: t('Purple to green'),
  orangePurple: t('Orange to purple'),
  pinkGreen: t('Pink to green'),
  warmCool: t('Warm to cool'),
  redYellowBlue: t('Red, yellow, blue'),
}

export function SettingsSection(props: SectionProps) {
  const { survey, onChange, writing } = props
  const places = usePlaces(survey.place)
  const set = (changes: Partial<SurveyDocument>) => {
    onChange({ ...survey, ...changes })
  }
  return (
    <>
      <Card title={t('Place')}>
        <Field label={t('Where people leave their answers')}>
          <Select
            aria-label={t('Where people leave their answers')}
            value={survey.place ?? ''}
            onChange={(event) => {
              set({ place: event.target.value || null })
            }}
          >
            <option value="">{t('Choose a place …')}</option>
            {places.map((place) => (
              <option key={place.id} value={place.id}>
                {place.name}
              </option>
            ))}
          </Select>
        </Field>
        {places.length === 0 && (
          <Notice>
            {t('There is no finished place yet.')} <Link to="../../places">{t('Create one')}</Link>
          </Notice>
        )}
      </Card>
      <FloorsCard {...props} />
      <MarkerCard {...{ survey, set, writing }} />
      <OthersCard {...{ survey, set, writing }} />
    </>
  )
}

/** What others may see. What somebody says about themselves is never part of it. */
const forOthers = ({ questions }: SurveyDocument) => questions.filter((question) => !question.about_person)

interface PartProps {
  survey: SurveyDocument
  set: (changes: Partial<SurveyDocument>) => void
  writing: SectionProps['writing']
}

function MarkerCard({ survey, set, writing }: PartProps) {
  const { look } = useProject()
  const scales = forOthers(survey).filter(scaleOf)
  const chosen = scales.find((question) => question.key === survey.marker_question)
  const ends = chosen && scaleOf(chosen)
  const say = (text: Record<string, string> | undefined) => text?.[writing.defaultLanguage] ?? ''
  return (
    <Card title={t('Colour of the markers')}>
      <Field
        label={t('Colour shows the answer to')}
        help={t('Only questions with a scale can give a colour.')}
      >
        <Select
          aria-label={t('Colour shows the answer to')}
          value={survey.marker_question ?? ''}
          onChange={(event) => {
            set({ marker_question: event.target.value || null })
          }}
        >
          <option value="">{t('No question, all markers are grey')}</option>
          {scales.map((question) => (
            <option key={question.key} value={question.key}>
              {nameOf(question.label, writing.defaultLanguage, question.key)}
            </option>
          ))}
        </Select>
      </Field>
      <Field
        label={t('Colours')}
        help={t('The first is the hardest to mistake for the colour of your project.')}
      >
        <Select
          aria-label={t('Colours')}
          value={survey.palette}
          onChange={(event) => {
            set({ palette: event.target.value as SurveyDocument['palette'] })
          }}
        >
          {scalesFor(look.field).map((key) => (
            <option key={key} value={key}>
              {PALETTES[key]}
            </option>
          ))}
        </Select>
      </Field>
      <Scale label={t('Colours')} scale={survey.palette} low={say(ends?.low)} high={say(ends?.high)} />
    </Card>
  )
}

function OthersCard({ survey, set, writing }: PartProps) {
  const others = survey.others_answers
  return (
    <Card title={t('Answers of other people')}>
      <p>{t('Seeing what others said can influence an answer. That is why this is off at first.')}</p>
      <Switch
        label={t('Participants see each other’s markers')}
        checked={others.shown}
        onChange={(shown) => {
          set({ others_answers: { ...others, shown } })
        }}
      />
      {others.shown && (
        <>
          <Switch
            label={t('Only after an owner has approved them')}
            checked={others.approval}
            onChange={(approval) => {
              set({ others_answers: { ...others, approval } })
            }}
          />
          <Field label={t('Which answers can be read')} help={t('Be careful with open texts.')}>
            <ChoiceList>
              {forOthers(survey).map((question) => (
                <Choice
                  key={question.key}
                  kind="many"
                  name={`others-${question.key}`}
                  checked={others.questions.includes(question.key)}
                  onChange={(on) => {
                    const rest = others.questions.filter((key) => key !== question.key)
                    set({ others_answers: { ...others, questions: on ? [...rest, question.key] : rest } })
                  }}
                >
                  {nameOf(question.label, writing.defaultLanguage, question.key)}
                </Choice>
              ))}
            </ChoiceList>
          </Field>
        </>
      )}
    </Card>
  )
}
