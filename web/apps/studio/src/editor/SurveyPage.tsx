import type { StudioSurvey } from '@wellspace/api'
import { LanguagePicker, Segments } from '@wellspace/design'
import { useSuspenseQuery } from '@tanstack/react-query'
import { type ComponentType, useState } from 'react'
import { Link, useParams } from 'react-router'

import { read } from '../data'
import { useProject } from '../ui/parts'
import { LeaveGuard, SaveBar } from '../ui/saving'
import { SurveyFrame } from '../ui/SurveyFrame'
import { LANGUAGES } from './document'
import type { SectionName, Spot } from './missing'
import { PublishCard } from './PublishCard'
import { QuestionnairesSection } from './QuestionnairesSection'
import { QuestionsSection } from './QuestionsSection'
import type { QuestionsProps } from './section'
import { SettingsSection } from './SettingsSection'
import { StationsSection } from './StationsSection'
import { TextsSection } from './TextsSection'
import { useDraft } from './useDraft'
import { t } from '../words'

const SECTIONS = {
  texts: { label: t('Texts'), Section: TextsSection },
  questions: { label: t('Questions'), Section: QuestionsSection },
  questionnaires: { label: t('Questionnaires'), Section: QuestionnairesSection },
  stations: { label: t('Stations'), Section: StationsSection },
  settings: { label: t('Place and display'), Section: SettingsSection },
} satisfies Record<SectionName, { label: string; Section: ComponentType<QuestionsProps> }>

const TABS = Object.entries(SECTIONS).map(([value, { label }]) => ({ value: value as SectionName, label }))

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
  const { Section } = SECTIONS[tab]
  const show = ({ section, question, language: missing }: Spot) => {
    setTab(section)
    setOpen(question)
    if (missing) setChosen(missing)
  }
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
      <PublishCard {...{ project, draft, isOwner }} onShow={show} />
      <div className="editor-bar">
        <Segments label={t('Parts of the survey')} options={TABS} value={tab} onChange={setTab} />
        <LanguagePicker
          label={t('Language you are writing in')}
          languages={LANGUAGES.filter(({ code }) => document.languages.includes(code))}
          value={language}
          onChange={setChosen}
        />
      </div>
      <fieldset className="editor" disabled={!isOwner}>
        <Section
          survey={document}
          open={open}
          onChange={change}
          onOpen={setOpen}
          writing={{ language, defaultLanguage: document.default_language }}
        />
      </fieldset>
      <LeaveGuard changed={draft.changed} />
    </SurveyFrame>
  )
}
