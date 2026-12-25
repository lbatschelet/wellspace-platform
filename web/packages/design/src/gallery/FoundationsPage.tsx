import { Card, Scale, type ScaleName, SCALES, Wordmark } from '..'

const COLOURS = [
  ['--accent', 'Shade', 'Buttons and what is chosen'],
  ['--mark', 'Sun', 'Small marks on shade'],
  ['--accent-soft', 'Half shade', 'Quiet buttons, selected rows'],
  ['--text', 'Text', 'All reading text'],
  ['--text-soft', 'Soft text', 'Hints and labels'],
  ['--surface-sunken', 'Ground', 'Behind cards'],
  ['--success', 'Done', 'Saved, approved'],
  ['--warning', 'Careful', 'Waiting, incomplete'],
  ['--danger', 'Problem', 'Errors, deleting'],
] as const

const SIZES = [
  ['--size-xxl', 'Key figure 247', 700],
  ['--size-xl', 'Page title', 700],
  ['--size-l', 'How do you feel here?', 700],
  ['--size-m', 'Body text and controls, never smaller in a field', 400],
  ['--size-s', 'Hints, ends of a slider, table heads', 400],
] as const

/** Every colour and size by its name, read live from the tokens. */
export function FoundationsPage() {
  return (
    <main className="gallery-page">
      <h1>Colour and type</h1>
      <Card title="Sun and shade">
        <p>
          Shade does the work and a spot of sun marks what is chosen. The strong colours belong to the
          answers.
        </p>
        <div className="gallery-swatches">
          {COLOURS.map(([token, name, use]) => (
            <div key={token}>
              <i style={{ background: `var(${token})` }} />
              <strong>{name}</strong>
              <small>{use}</small>
            </div>
          ))}
        </div>
      </Card>
      <div className="gallery-columns" data-wide>
        <Card title="Type: Figtree">
          {SIZES.map(([token, sample, weight]) => (
            <p key={token} style={{ fontSize: `var(${token})`, fontWeight: weight, lineHeight: 1.25 }}>
              {sample}
            </p>
          ))}
          <div className="gallery-row">
            <Wordmark light="feel" bold="vonRoll" />
            <Wordmark light="wohl" bold="Opti" />
            <Wordmark light="well" bold="space" />
          </div>
        </Card>
        <Card title="Seven colour scales for answers">
          {(Object.keys(SCALES) as ScaleName[]).map((scale) => (
            <Scale key={scale} label={scale} scale={scale} low="Low" high="High" />
          ))}
        </Card>
      </div>
    </main>
  )
}
