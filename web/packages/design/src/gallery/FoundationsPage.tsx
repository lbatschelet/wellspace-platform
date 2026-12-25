import type { CSSProperties } from 'react'

import { Card, Scale, type ScaleName, SCALES, scalesFor, schemeStyle, Wordmark } from '..'
import { NAMED_SCHEMES } from './schemes'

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
        <Card title="Special Gothic, three widths">
          <Wordmark light="feel" bold="vonRoll" />
          <Wordmark light="wohl" bold="Opti" />
          <Wordmark light="well" bold="space" />
          <p>
            The narrow cut opens a project’s name, the wide one carries questions and figures, and the normal
            one is for everything you read or press.
          </p>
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
