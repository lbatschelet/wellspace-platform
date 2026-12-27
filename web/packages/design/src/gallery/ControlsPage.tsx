import { useState } from 'react'

import {
  Badge,
  Button,
  Card,
  Choice,
  ChoiceList,
  Empty,
  Field,
  IconButton,
  Notice,
  PointedSpot,
  PictureChoice,
  PictureList,
  RankedChoice,
  RatedChoice,
  Scale,
  type ScaleName,
  Segments,
  Select,
  Slider,
  SortableList,
  Switch,
  TextArea,
  TextInput,
  Tray,
} from '..'
import desk from './place-desk.webp'
import phone from './place-phone.webp'

const SHADE = { min: 0, max: 100, step: 5, low: 'Negative', high: 'Positive' }

function Buttons() {
  return (
    <Card title="Buttons">
      <div className="gallery-row">
        <Button kind="primary" icon="plus">
          Add question
        </Button>
        <Button>Cancel</Button>
        <Button kind="danger" icon="trash">
          Delete
        </Button>
        <Button kind="quiet">Skip</Button>
        <Button disabled>Not now</Button>
      </div>
      <div className="gallery-row">
        <Button kind="primary" size="small" icon="publish">
          Publish
        </Button>
        <Button size="small" icon="edit">
          Edit
        </Button>
        <IconButton icon="info" label="Information" />
        <IconButton icon="close" label="Close" kind="quiet" />
      </div>
    </Card>
  )
}

function Sliders({ scale }: { scale: ScaleName }) {
  const [plain, setPlain] = useState<number | null>(72)
  const [fresh, setFresh] = useState<number | null>(null)
  const [rated, setRated] = useState<number | null>(80)
  const [ticked, setTicked] = useState(true)
  return (
    <Card title="Sliders">
      <Field label="Not touched yet">
        <Slider label="Not touched yet" {...SHADE} value={fresh} onChange={setFresh} />
      </Field>
      <Field label="Answered">
        <Slider label="Answered" {...SHADE} value={plain} onChange={setPlain} />
      </Field>
      <Field label="Tick, then rate">
        <RatedChoice
          name="rated"
          label="Shade"
          checked={ticked}
          onCheck={setTicked}
          {...SHADE}
          value={rated}
          onChange={setRated}
        />
      </Field>
      <Field label="One answer to read">
        <Scale label="One answer" scale={scale} low="Not good at all" high="Very good" at={0.8} />
      </Field>
    </Card>
  )
}

function Choices() {
  const [one, setOne] = useState('Every day')
  const [many, setMany] = useState(['Trees'])
  const [first, setFirst] = useState(['Water'])
  return (
    <Card title="Choices">
      <Field label="One answer">
        <ChoiceList>
          {['Every day', 'Sometimes', 'First time'].map((name) => (
            <Choice
              key={name}
              kind="one"
              name="one"
              checked={one === name}
              onChange={() => {
                setOne(name)
              }}
            >
              {name}
            </Choice>
          ))}
        </ChoiceList>
      </Field>
      <Field label="Several answers">
        <ChoiceList>
          {['Trees', 'Water', 'Benches'].map((name) => (
            <Choice
              key={name}
              kind="many"
              name="many"
              checked={many.includes(name)}
              onChange={(checked) => {
                setMany(checked ? [...many, name] : many.filter((other) => other !== name))
              }}
            >
              {name}
            </Choice>
          ))}
        </ChoiceList>
      </Field>
      <Field label="Two places to give away">
        <ChoiceList inOrder>
          {['Trees', 'Water', 'Benches'].map((name) => (
            <RankedChoice
              key={name}
              label={name}
              place={first.includes(name) ? first.indexOf(name) + 1 : null}
              placeLabel={`Place ${first.indexOf(name) + 1}`}
              full={first.length === 2}
              onTap={() => {
                const others = first.filter((other) => other !== name)
                setFirst(first.includes(name) ? others : [...others, name])
              }}
            />
          ))}
        </ChoiceList>
      </Field>
      <Field label="A few pictures">
        <PictureList>
          {['The square seen from a phone', 'The square on a wide screen'].map((name, index) => (
            <PictureChoice
              key={name}
              name="pictures"
              label={name}
              src={[phone, desk][index] ?? ''}
              caption
              checked={one === name}
              onChoose={() => {
                setOne(name)
              }}
            />
          ))}
        </PictureList>
      </Field>
      <Field label="Spots on the map">
        <PointedSpot name="Spot 1" removeLabel="Remove spot 1" onRemove={() => undefined}>
          <TextArea aria-label="Why this spot?" placeholder="Why this spot?" />
        </PointedSpot>
        <PointedSpot name="Spot 2" removeLabel="Remove spot 2" onRemove={() => undefined} />
        <div>
          <Button icon="pinAdd">Point at another spot</Button>
        </div>
      </Field>
    </Card>
  )
}

function Fields() {
  return (
    <Card title="Fields">
      <Field label="Name of the station" required requiredLabel="required">
        <TextInput aria-label="Name of the station" defaultValue="Tram stop" />
      </Field>
      <Field label="Short link" error="This link is already in use">
        <TextInput aria-label="Short link" defaultValue="tram" />
      </Field>
      <Field label="Questionnaire">
        <Select aria-label="Questionnaire">
          <option>Same as the project</option>
          <option>Short version</option>
        </Select>
      </Field>
      <Field label="Info text" help="Shown the first time someone opens the survey.">
        <TextArea aria-label="Info text" defaultValue="Welcome! Tell us how you feel in this street." />
      </Field>
    </Card>
  )
}

function Order() {
  const [names, setNames] = useState(['Shade', 'Noise', 'Greenery', 'Traffic'])
  const [kiosk, setKiosk] = useState(true)
  const [random, setRandom] = useState(false)
  const move = (from: number, to: number) => {
    const next = names.filter((_, index) => index !== from)
    next.splice(to, 0, names[from] ?? '')
    setNames(next)
  }
  return (
    <Card title="Order and settings">
      <SortableList
        items={names.map((name, index) => ({
          id: name,
          content: name,
          moveLabel: `Move ${name}, ${index + 1} of ${names.length}`,
        }))}
        onMove={move}
      />
      <div>
        <Switch label="Restart after 60 seconds without use" checked={kiosk} onChange={setKiosk} />
        <Switch label="Show questions in random order" checked={random} onChange={setRandom} />
      </div>
    </Card>
  )
}

function Messages() {
  const [floor, setFloor] = useState('1')
  return (
    <Card title="Messages and states">
      <Notice>The survey opens on 1 June.</Notice>
      <Notice kind="success">Everything is saved.</Notice>
      <Notice kind="warning">Two texts are not translated yet.</Notice>
      <Notice kind="error">The answer could not be sent. We will try again.</Notice>
      <div className="gallery-row">
        <Badge icon="edit">Draft</Badge>
        <Badge kind="success" icon="success">
          Approved
        </Badge>
        <Badge kind="warning" icon="clock">
          Waiting
        </Badge>
        <Badge kind="error" icon="error">
          Failed
        </Badge>
      </div>
      <div className="gallery-row">
        <Tray direction="column">
          <Segments
            label="Floor"
            direction="column"
            options={['2', '1', '0', '-1'].map((value) => ({ value, label: value }))}
            value={floor}
            onChange={setFloor}
          />
        </Tray>
        <Empty title="No stations yet" icon="qrCode" action={<Button icon="plus">Add station</Button>}>
          A station has its own link and QR code.
        </Empty>
      </div>
    </Card>
  )
}

export function ControlsPage({ scale }: { scale: ScaleName }) {
  return (
    <main className="gallery-page">
      <h1>Controls</h1>
      <div className="gallery-columns">
        <Sliders scale={scale} />
        <Choices />
        <Buttons />
        <Fields />
        <Order />
        <Messages />
      </div>
    </main>
  )
}
