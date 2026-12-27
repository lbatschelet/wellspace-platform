import { Card, Field, Select, Switch } from '@wellspace/design'
import { LocalText } from '@wellspace/questions/editors'

import { LANGUAGES, withLanguage } from './document'
import { FormattedText } from './FormattedText'
import { LogosCard } from './LogosCard'
import type { SectionProps } from './section'
import { t } from '../words'

export function TextsSection(props: SectionProps) {
  const { survey, onChange, writing } = props
  return (
    <>
      <Card title={t('Texts')}>
        <LocalText
          label={t('Title')}
          text={survey.title}
          writing={writing}
          onChange={(title) => {
            onChange({ ...survey, title })
          }}
        />
        <FormattedText
          links
          label={t('Information')}
          help={t('Opens when someone visits for the first time. Leave an empty line between paragraphs.')}
          rows={8}
          text={survey.info}
          writing={writing}
          onChange={(info) => {
            onChange({ ...survey, info })
          }}
        />
        <FormattedText
          links={false}
          label={t('Consent, optional')}
          help={t('If you write something here, people have to agree to it before they can answer.')}
          rows={4}
          text={survey.consent}
          writing={writing}
          onChange={(consent) => {
            onChange({ ...survey, consent })
          }}
        />
      </Card>
      <LogosCard {...props} />
      <Card title={t('Languages')}>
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
        <Field label={t('Default language')} help={t('Used where a translation is missing.')}>
          <Select
            aria-label={t('Default language')}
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
