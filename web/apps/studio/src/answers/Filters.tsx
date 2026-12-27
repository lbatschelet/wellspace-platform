import type { SurveyDocument } from '@wellspace/api'
import { Field, Select, TextInput } from '@wellspace/design'

import type { Wanted } from '../data'
import { nameOf } from '../editor/document'
import { t } from '../words'
import { AnswerSearch } from './AnswerSearch'

const ANY = 'any'
const NONE = 'none'

interface FiltersProps {
  survey: SurveyDocument
  wanted: Wanted
  onChange: (change: Partial<Wanted>) => void
}

/** Which answers are listed, apart from the shelf. */
export function Filters({ survey, wanted, onChange }: FiltersProps) {
  return (
    <div className="filters">
      <AnswerSearch
        onSearch={(search) => {
          onChange({ search })
        }}
      />
      {survey.stations.length > 0 && (
        <Field label={t('Station')}>
          <Select
            aria-label={t('Station')}
            value={wanted.station === null ? ANY : wanted.station ? `at ${wanted.station}` : NONE}
            onChange={({ target: { value } }) => {
              onChange({ station: value === ANY ? null : value === NONE ? '' : value.slice(3) })
            }}
          >
            <option value={ANY}>{t('All stations')}</option>
            <option value={NONE}>{t('Without a station')}</option>
            {survey.stations.map((station) => (
              <option key={station.key} value={`at ${station.key}`}>
                {nameOf(station.name, survey.default_language, station.key)}
              </option>
            ))}
          </Select>
        </Field>
      )}
      <Day
        label={t('From')}
        onChange={(first_day) => {
          onChange({ first_day })
        }}
      />
      <Day
        label={t('Until')}
        onChange={(last_day) => {
          onChange({ last_day })
        }}
      />
    </div>
  )
}

function Day({ label, onChange }: { label: string; onChange: (day: string | null) => void }) {
  return (
    <Field label={label}>
      <TextInput
        type="date"
        aria-label={label}
        min="2000-01-01"
        max="2100-01-01"
        onChange={({ target }) => {
          // While somebody types a year, it is the year 2 at first.
          if (target.validity.valid) onChange(target.value || null)
        }}
      />
    </Field>
  )
}
