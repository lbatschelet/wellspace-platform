import type { StudioSurvey, SurveyDocument } from '@wellspace/api'
import { Button, ConfirmDialog, LanguagePicker, Notice, Segments } from '@wellspace/design'
import type { Writing } from '@wellspace/questions/editors'
import { useSuspenseQuery } from '@tanstack/react-query'
import { type ComponentType, useState } from 'react'
import { Link, useParams } from 'react-router'

import { read } from '../data'
import { StateBadge } from '../projects/SurveysPage'
import { ErrorNotice, Page, useProject } from '../ui/parts'
import { LANGUAGES } from './document'
import { PublishCard } from './PublishCard'
import { QuestionnairesSection } from './QuestionnairesSection'
import { QuestionsSection } from './QuestionsSection'
import { SettingsSection } from './SettingsSection'
import { StationsSection } from './StationsSection'
import { TextsSection } from './TextsSection'
import { type Draft, useDraft } from './useDraft'
import { t } from '../words'

export interface SectionProps {
  survey: SurveyDocument
  onChange: (survey: SurveyDocument) => void
  writing: Writing
  /** The part of the web address that belongs to this survey. */
  address: string
}

const SECTIONS = {
  texts: { label: t('Texts'), Section: TextsSection },
  questions: { label: t('Questions'), Section: QuestionsSection },
  questionnaires: { label: t('Questionnaires'), Section: QuestionnairesSection },
  stations: { label: t('Stations'), Section: StationsSection },
  settings: { label: t('Place and display'), Section: SettingsSection },
} satisfies Record<string, { label: string; Section: ComponentType<SectionProps> }>

type SectionName = keyof typeof SECTIONS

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
  const { Section } = SECTIONS[tab]
  return (
    <Page
      title={document.title[document.default_language] ?? survey.key}
      actions={<StateBadge open={survey.open} published={survey.published.length} />}
    >
      <div className="line">
        <Link to="answers">{t('See answers')}</Link>
        {survey.published.length > 0 && (
          <a href={`/s/${survey.key}`} target="_blank" rel="noreferrer">
            {t('Open survey')}
          </a>
        )}
      </div>
      <SaveBar draft={draft} isOwner={isOwner} />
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
          onChange={change}
          writing={{ language, defaultLanguage: document.default_language }}
          address={survey.key}
        />
      </fieldset>
      <PublishCard {...{ project, draft, isOwner }} />
      {draft.blocker.state === 'blocked' && (
        <ConfirmDialog
          title={t('Leave without saving?')}
          confirmLabel={t('Leave without saving')}
          cancelLabel={t('Stay here')}
          onConfirm={() => {
            draft.blocker.proceed?.()
          }}
          onCancel={() => {
            draft.blocker.reset?.()
          }}
        >
          {t('Your changes to this survey will be lost.')}
        </ConfirmDialog>
      )}
    </Page>
  )
}

function SaveBar({ draft, isOwner }: { draft: Draft; isOwner: boolean }) {
  if (!isOwner)
    return <Notice>{t('You are a reviewer. You can look at everything but not change it.')}</Notice>
  return (
    <>
      <ErrorNotice error={draft.error} />
      {draft.conflict && (
        <Button onClick={() => void draft.reload()}>
          {t('Discard my changes and load the other version')}
        </Button>
      )}
      <div className="save-bar">
        <span>{draft.changed ? t('You have unsaved changes.') : t('Everything is saved.')}</span>
        <Button kind="primary" disabled={!draft.changed || draft.busy} onClick={() => void draft.save()}>
          {t('Save')}
        </Button>
      </div>
    </>
  )
}
