import type { StudioSurvey } from '@wellspace/api'
import { LanguagePicker, Segments } from '@wellspace/design'
import { useQuery, useSuspenseQuery } from '@tanstack/react-query'
import { type ComponentType, useRef, useState } from 'react'
import { Link, useParams } from 'react-router'

import { read } from '../data'
import { Locked, useProject } from '../ui/parts'
import { LeaveGuard, SaveBar } from '../ui/saving'
import { SurveyFrame } from '../ui/SurveyFrame'
import { LANGUAGES } from './document'
import type { SectionName, Spot } from './missing'
import { PublishCard } from './PublishCard'
import { QuestionsSection } from './QuestionsSection'
import type { SectionProps } from './section'
import { SettingsSection } from './SettingsSection'
import { StationsSection } from './StationsSection'
import { TextsSection } from './TextsSection'
import { useDraft } from './useDraft'
import { t } from '../words'

const LABELS: Record<SectionName, string> = {
  texts: t('Texts'),
  questions: t('Questions'),
  stations: t('Stations'),
  settings: t('Place and display'),
}
const TABS = Object.entries(LABELS).map(([value, label]) => ({ value: value as SectionName, label }))

/** The parts beside the questions. */
const SECTIONS: Partial<Record<SectionName, ComponentType<SectionProps>>> = {
  texts: TextsSection,
  stations: StationsSection,
  settings: SettingsSection,
}

export function SurveyPage() {
  const project = useProject()
  const { survey: id = '' } = useParams()
  const { data: survey } = useSuspenseQuery(read.survey(project.id, id))
  return <SurveyEditor key={survey.id} project={project.id} survey={survey} isOwner={project.isOwner} />
}

function SurveyEditor(props: { project: string; survey: StudioSurvey; isOwner: boolean }) {
  const { project, isOwner } = props
  const draft = useDraft(project, props.survey)
  const { survey, document, change } = draft
  const [tab, setTab] = useState<SectionName>('texts')
  const [chosen, setChosen] = useState<string | null>(null)
  const language = chosen && document.languages.includes(chosen) ? chosen : document.default_language
  const [open, setOpen] = useState<string | null>(null)
  const [questionnaire, setQuestionnaire] = useState<string | null>(null)
  const bar = useRef<HTMLDivElement>(null)
  const { data } = useQuery(read.problems(project, survey.id, survey.revision))
  // The list belongs to the saved draft, so it says nothing about unsaved changes.
  const problems = data && !draft.changed ? data.problems : []
  const show = ({ section, question, questionnaire: asking, language: missing }: Spot) => {
    setTab(section)
    setOpen(question)
    if (asking) setQuestionnaire(asking)
    if (missing) setChosen(missing)
    bar.current?.scrollIntoView()
  }
  const part = {
    ...{ survey: document, onChange: change },
    writing: { language, defaultLanguage: document.default_language },
  }
  const Section = SECTIONS[tab]
  return (
    <SurveyFrame
      survey={survey}
      document={document}
      links={
        <>
          <Link to=".." relative="path">
            {t('Overview')}
          </Link>
          <Link to="../answers" relative="path">
            {t('See answers')}
          </Link>
        </>
      }
    >
      <SaveBar
        {...draft}
        mayWrite={isOwner}
        onSave={() => void draft.save()}
        onReload={() => void draft.reload()}
      />
      <PublishCard {...{ project, draft, problems, isOwner }} onShow={show} />
      <div ref={bar} className="editor-bar">
        <Segments label={t('Parts of the survey')} options={TABS} value={tab} onChange={setTab} />
        <LanguagePicker
          label={t('Language you are writing in')}
          languages={LANGUAGES.filter(({ code }) => document.languages.includes(code))}
          value={language}
          onChange={setChosen}
        />
      </div>
      {Section ? (
        <Locked>
          <Section {...part} />
        </Locked>
      ) : (
        <QuestionsSection
          {...{ ...part, problems, open, questionnaire }}
          onOpen={(id) => {
            setOpen(id)
            // What is opened begins at the top, however far down the list it was chosen.
            bar.current?.scrollIntoView({ block: 'nearest' })
          }}
          onQuestionnaire={setQuestionnaire}
        />
      )}
      <LeaveGuard changed={draft.changed} />
    </SurveyFrame>
  )
}
