import type { SurveyDocument } from '@wellspace/api'
import { Card, Choice, ChoiceList, Field, Notice, Scale, scalesFor, Select, Switch } from '@wellspace/design'
import { Link } from 'react-router'

import { useProject } from '../ui/parts'
import type { SectionProps } from './SurveyPage'
import { usePlaces } from './usePlaces'

const PALETTES: Record<SurveyDocument['palette'], string> = {
  default: 'Red to blue',
  brownTeal: 'Brown to teal',
  purpleGreen: 'Purple to green',
  orangePurple: 'Orange to purple',
  pinkGreen: 'Pink to green',
  warmCool: 'Warm to cool',
  redYellowBlue: 'Red, yellow, blue',
}

export function SettingsSection({ survey, onChange, writing }: SectionProps) {
  const places = usePlaces()
  const set = (changes: Partial<SurveyDocument>) => {
    onChange({ ...survey, ...changes })
  }
  return (
    <>
      <Card title="Place">
        <Field label="Where people leave their answers">
          <Select
            aria-label="Where people leave their answers"
            value={survey.place ?? ''}
            onChange={(event) => {
              set({ place: event.target.value || null })
            }}
          >
            <option value="">Choose a place …</option>
            {places.map((place) => (
              <option key={place.id} value={place.id}>
                {place.name}
              </option>
            ))}
          </Select>
        </Field>
        {places.length === 0 && (
          <Notice>
            There is no finished place yet. <Link to="../../places">Create one</Link>
          </Notice>
        )}
      </Card>
      <MarkerCard {...{ survey, set, writing }} />
      <OthersCard {...{ survey, set, writing }} />
    </>
  )
}

interface PartProps {
  survey: SurveyDocument
  set: (changes: Partial<SurveyDocument>) => void
  writing: SectionProps['writing']
}

function MarkerCard({ survey, set, writing }: PartProps) {
  const { look } = useProject()
  const sliders = survey.questions.filter((question) => question.type === 'slider')
  const chosen = sliders.find((question) => question.key === survey.marker_question)
  const say = (text: Record<string, string> | undefined) => text?.[writing.defaultLanguage] ?? ''
  return (
    <Card title="Colour of the markers">
      <Field label="Colour shows the answer to" help="Only slider questions can give a colour.">
        <Select
          aria-label="Colour shows the answer to"
          value={survey.marker_question ?? ''}
          onChange={(event) => {
            set({ marker_question: event.target.value || null })
          }}
        >
          <option value="">No question, all markers are grey</option>
          {sliders.map((question) => (
            <option key={question.key} value={question.key}>
              {say(question.label) || question.key}
            </option>
          ))}
        </Select>
      </Field>
      <Field label="Colours" help="The first is the hardest to mistake for the colour of your project.">
        <Select
          aria-label="Colours"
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
      <Scale label="Colours" scale={survey.palette} low={say(chosen?.low)} high={say(chosen?.high)} />
    </Card>
  )
}

function OthersCard({ survey, set, writing }: PartProps) {
  const others = survey.others_answers
  return (
    <Card title="Answers of other people">
      <p>Seeing what others said can influence an answer. That is why this is off at first.</p>
      <Switch
        label="Participants see each other’s markers"
        checked={others.shown}
        onChange={(shown) => {
          set({ others_answers: { ...others, shown } })
        }}
      />
      {others.shown && (
        <>
          <Switch
            label="Only after an owner has approved them"
            checked={others.approval}
            onChange={(approval) => {
              set({ others_answers: { ...others, approval } })
            }}
          />
          <Field label="Which answers can be read" help="Be careful with open texts.">
            <ChoiceList>
              {survey.questions.map((question) => (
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
                  {question.label[writing.defaultLanguage] ?? question.key}
                </Choice>
              ))}
            </ChoiceList>
          </Field>
        </>
      )}
    </Card>
  )
}
