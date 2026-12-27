import type { StudioSurvey, Submission } from '@wellspace/api'
import { Notice } from '@wellspace/design'
import { spotsOf } from '@wellspace/questions'
import { fetchPlace } from '@wellspace/viewer'
import { useQuery } from '@tanstack/react-query'

import { fit, tilesFor, toPixel } from '../places/tiles'
import { t } from '../words'

/** The popup of a row has to know its height before the place is there. */
export const SPOT_MAP = { width: 320, height: 220 }

interface SpotMapProps {
  item: Submission
  survey: StudioSurvey
}

/** What the person pointed at when asked where something is. */
function pointedAt({ answers }: Submission, { document }: StudioSurvey): Corner[] {
  return answers.flatMap(({ question: key, state, value }) => {
    const question = document.questions.find((entry) => entry.key === key)
    if (!question || state !== 'answered') return []
    return spotsOf(question, value).map(({ e, n }): Corner => [e, n])
  })
}

/** Where an answer was given, on the flat map of the place it was given in. */
export function SpotMap({ item, survey }: SpotMapProps) {
  const version = survey.published.find(({ number }) => number === item.survey_version)
  if (!version) return <Failed />
  return <MapOf place={version.place} position={item.position} pointed={pointedAt(item, survey)} />
}

function Failed() {
  return <Notice kind="error">{t('The place could not be loaded.')}</Notice>
}

interface MapOfProps {
  place: string
  position: Submission['position']
  pointed: Corner[]
}

function MapOf({ place, position: { e, n }, pointed }: MapOfProps) {
  const { data, isError } = useQuery({
    queryKey: ['place', place],
    queryFn: () => fetchPlace(place),
    // A version of a place never changes.
    staleTime: Infinity,
  })
  if (isError) return <Failed />
  return (
    <figure className="answer-map">
      {data ? (
        <Plan boundary={data.boundary} spot={[e, n]} pointed={pointed} />
      ) : (
        <div className="answer-map-empty" />
      )}
      <figcaption>
        <span>{`${Math.round(e).toLocaleString('de-CH')} / ${Math.round(n).toLocaleString('de-CH')}`}</span>
        <span>© swisstopo</span>
      </figcaption>
    </figure>
  )
}

type Corner = [number, number]

/**
 * Always shows the whole place. If the map were centred on the answer, its pictures would tell swisstopo which
 * answer somebody looks at.
 */
function Plan({ boundary, spot, pointed }: { boundary: Corner[]; spot: Corner; pointed: Corner[] }) {
  const window = fit(boundary, SPOT_MAP)
  const corners = boundary.map((corner) => toPixel(window, SPOT_MAP, corner))
  const { x, y } = toPixel(window, SPOT_MAP, spot)
  return (
    <svg
      viewBox={`0 0 ${SPOT_MAP.width} ${SPOT_MAP.height}`}
      role="img"
      aria-label={t('Map of the place with the spot of this answer')}
    >
      <g>
        {tilesFor(window, SPOT_MAP).map((tile) => (
          <image key={tile.url} href={tile.url} x={tile.x} y={tile.y} width={256.5} height={256.5} />
        ))}
      </g>
      <polygon
        className="answer-area"
        points={corners.map((corner) => `${corner.x},${corner.y}`).join(' ')}
      />
      <circle className="answer-dot" cx={x} cy={y} r={7} />
      {pointed.map((corner, index) => {
        const at = toPixel(window, SPOT_MAP, corner)
        return (
          <g key={index} className="answer-pointed">
            <circle cx={at.x} cy={at.y} r={8} />
            <text x={at.x} y={at.y}>
              {index + 1}
            </text>
          </g>
        )
      })}
    </svg>
  )
}
