import type { CSSProperties } from 'react'

import {
  Card,
  Icon,
  type IconName,
  ProjectName,
  Scale,
  type ScaleName,
  SCALES,
  scalesFor,
  schemeStyle,
} from '..'
import { NAMED_SCHEMES } from './schemes'

const ICONS: [IconName, string][] = [
  ['pinAdd', 'Add an answer'],
  ['tap', 'Tap a spot'],
  ['send', 'Send'],
  ['trash', 'Throw away'],
  ['translate', 'Language'],
  ['info', 'About'],
  ['overview', 'Overview'],
  ['answers', 'Answers'],
  ['question', 'Questions'],
  ['questionnaire', 'Questionnaires'],
  ['qrCode', 'Stations'],
  ['place', 'Places'],
  ['people', 'People'],
  ['publish', 'Publish'],
  ['save', 'Save'],
  ['edit', 'Edit'],
  ['download', 'Download'],
  ['upload', 'Upload'],
  ['archive', 'Set aside'],
  ['clock', 'Waiting'],
  ['success', 'Approved'],
  ['undo', 'Undo'],
  ['search', 'Search'],
  ['palette', 'Colours'],
]

/** The schemes, the answer colours and the type, read live from the code. */
export function FoundationsPage() {
  return (
    <main className="gallery-page">
      <h1>One colour per project</h1>
      <div className="gallery-pairs">
        {NAMED_SCHEMES.map((scheme) => (
          <div
            key={scheme.label}
            className="gallery-pair"
            data-scheme
            style={schemeStyle(scheme) as CSSProperties}
          >
            <p>{scheme.label}</p>
            <div>
              Answer colours that fit
              <Scale
                label={`${scheme.label}, answer colours`}
                scale={scalesFor(scheme.field)[0] ?? 'default'}
                low="Low"
                high="High"
              />
            </div>
          </div>
        ))}
      </div>
      <div className="gallery-columns" data-wide>
        <Card title="Special Gothic">
          <ProjectName slanted="feel">vonRoll</ProjectName>
          <ProjectName slanted="wohl">Opti</ProjectName>
          <ProjectName slanted="Zürich ">West</ProjectName>
          <ProjectName>Turbinenplatz</ProjectName>
          <p className="gallery-question">How do you feel here?</p>
          <p>
            Special Gothic throughout: very wide for questions and figures, normal for everything you read or
            press. The first part of a project’s name is light and slanted.
          </p>
        </Card>
        <Card title="Icons">
          <ul className="gallery-icons">
            {ICONS.map(([name, meaning]) => (
              <li key={name}>
                <Icon name={name} />
                {meaning}
              </li>
            ))}
          </ul>
        </Card>
        <Card title="Seven scales for answers">
          {(Object.keys(SCALES) as ScaleName[]).map((scale) => (
            <Scale key={scale} label={scale} scale={scale} low="Low" high="High" />
          ))}
        </Card>
      </div>
    </main>
  )
}
