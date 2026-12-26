import type { AppText } from '@wellspace/api'
import { Card, Field, LanguagePicker, Switch, TextArea } from '@wellspace/design'
import { studioLanguage } from '@wellspace/words'
import { useState } from 'react'

import { LANGUAGES } from '../editor/document'
import { LeaveGuard, SaveBar } from '../ui/saving'
import { t } from '../words'
import { gaps, isMissing, withChange, written } from './entries'
import { type Source, useTexts } from './useTexts'

export interface TextsEditorProps extends Source {
  entries: AppText[]
  mayWrite: boolean
}

/** All texts of the survey app in one language. An empty field leaves the usual text, which stands in grey. */
export function TextsEditor({ entries, mayWrite, ...source }: TextsEditorProps) {
  const texts = useTexts(source)
  const [language, setLanguage] = useState<string>(studioLanguage())
  const [onlyMissing, setOnlyMissing] = useState(false)
  const missing = entries.filter((entry) => isMissing(entry, language))
  const shown = onlyMissing && missing.length > 0 ? missing : entries
  return (
    <>
      <SaveBar
        {...texts}
        mayWrite={mayWrite}
        onSave={() => void texts.save()}
        onReload={() => void texts.reload()}
      />
      <div className="editor-bar">
        <LanguagePicker
          label={t('Language you are writing in')}
          languages={LANGUAGES}
          value={language}
          onChange={setLanguage}
        />
        {missing.length > 0 && (
          <Switch
            label={t('Show only missing texts ({count})', { count: missing.length })}
            checked={onlyMissing}
            onChange={setOnlyMissing}
          />
        )}
      </div>
      <fieldset className="editor" disabled={!mayWrite}>
        <Card>
          {shown.map((entry) => (
            <TextField
              key={entry.key}
              entry={entry}
              language={language}
              value={written(entry, language, texts.changes)}
              onChange={(text) => {
                texts.setChanges((now) => withChange(now, entry, language, text))
              }}
            />
          ))}
        </Card>
      </fieldset>
      <LeaveGuard changed={texts.changed} />
    </>
  )
}

interface TextFieldProps {
  entry: AppText
  language: string
  value: string
  onChange: (text: string) => void
}

function TextField({ entry, language, value, onChange }: TextFieldProps) {
  const name = entry.usual[studioLanguage()] ?? entry.key
  const keep = gaps(entry)
  const help = [
    isMissing(entry, language) && !value && t('Not translated yet.'),
    keep && t('Keep {gaps}: the app puts numbers there.', { gaps: keep }),
  ]
  return (
    <Field label={name} help={help.filter(Boolean).join(' ')}>
      <TextArea
        aria-label={name}
        lang={language}
        rows={name.length > 60 ? 2 : 1}
        maxLength={500}
        value={value}
        placeholder={entry.usual[language]}
        onChange={(event) => {
          onChange(event.target.value)
        }}
      />
    </Field>
  )
}
