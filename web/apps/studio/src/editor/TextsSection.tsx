import { Card, Field, Select, Switch } from '@wellspace/design'
import { LocalText } from '@wellspace/questions/editors'

import { LANGUAGES, withLanguage } from './document'
import type { SectionProps } from './SurveyPage'

export function TextsSection({ survey, onChange, writing }: SectionProps) {
  return (
    <>
      <Card title="Texts">
        <LocalText
          label="Title"
          text={survey.title}
          writing={writing}
          onChange={(title) => {
            onChange({ ...survey, title })
          }}
        />
        <LocalText
          label="Information"
          help="Opens when someone visits for the first time. Leave an empty line between paragraphs."
          rows={8}
          text={survey.info}
          writing={writing}
          onChange={(info) => {
            onChange({ ...survey, info })
          }}
        />
        <LocalText
          label="Consent, optional"
          help="If you write something here, people have to agree to it before they can answer."
          rows={4}
          text={survey.consent}
          writing={writing}
          onChange={(consent) => {
            onChange({ ...survey, consent })
          }}
        />
      </Card>
      <Card title="Languages">
        {LANGUAGES.map(({ code, name }) => (
          <Switch
            key={code}
            label={name}
            checked={survey.languages.includes(code)}
            disabled={code === survey.default_language}
            onChange={(on) => {
              onChange(withLanguage(survey, code, on))
            }}
          />
        ))}
        <Field label="Default language" help="Used where a translation is missing.">
          <Select
            aria-label="Default language"
            value={survey.default_language}
            onChange={(event) => {
              onChange({ ...survey, default_language: event.target.value })
            }}
          >
            {LANGUAGES.filter(({ code }) => survey.languages.includes(code)).map(({ code, name }) => (
              <option key={code} value={code}>
                {name}
              </option>
            ))}
          </Select>
        </Field>
      </Card>
    </>
  )
}
