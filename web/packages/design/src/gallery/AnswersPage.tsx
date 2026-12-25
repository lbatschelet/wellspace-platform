import { useState } from 'react'

import {
  Badge,
  Button,
  Card,
  Choice,
  ConfirmDialog,
  Empty,
  Navigation,
  ProjectName,
  scaleColour,
  type ScaleName,
  SearchInput,
  Select,
  SortHead,
  Table,
} from '..'

const STATES = {
  waiting: { label: 'Waiting', kind: 'warning', icon: 'clock' },
  approved: { label: 'Approved', kind: 'success', icon: 'success' },
  aside: { label: 'Set aside', kind: 'neutral', icon: 'archive' },
} as const

type State = keyof typeof STATES

interface Answer {
  id: number
  time: string
  station: string
  mood: number
  note: string
  state: State
}

const SAMPLE: Answer[] = [
  { id: 1, time: '14:32', station: 'Square', mood: 82, note: 'Lovely under the trees', state: 'waiting' },
  { id: 2, time: '14:18', station: 'Tram stop', mood: 24, note: 'No shade at all', state: 'waiting' },
  { id: 3, time: '13:55', station: 'Square', mood: 67, note: '', state: 'approved' },
  { id: 4, time: '13:40', station: 'School', mood: 91, note: 'Kids love the water', state: 'approved' },
  { id: 5, time: '12:07', station: 'Tram stop', mood: 50, note: 'test', state: 'aside' },
]

const PAGES = [
  { label: 'Overview', icon: 'overview' },
  { label: 'Answers', icon: 'answers' },
  { label: 'Questions', icon: 'question' },
  { label: 'Questionnaires', icon: 'questionnaire' },
  { label: 'Stations', icon: 'qrCode' },
  { label: 'Places', icon: 'place' },
  { label: 'People', icon: 'people' },
] as const

type SortBy = 'time' | 'mood'

function useAnswers() {
  const [answers, setAnswers] = useState(SAMPLE)
  const [selected, setSelected] = useState<number[]>([])
  const [search, setSearch] = useState('')
  const [state, setState] = useState<State | 'all'>('all')
  const [sort, setSort] = useState<{ by: SortBy; down: boolean }>({ by: 'time', down: true })
  const shown = answers
    .filter((answer) => state === 'all' || answer.state === state)
    .filter((answer) => `${answer.station} ${answer.note}`.toLowerCase().includes(search.toLowerCase()))
    .sort(
      (a, b) => (sort.by === 'mood' ? a.mood - b.mood : a.time.localeCompare(b.time)) * (sort.down ? -1 : 1),
    )
  const mark = (next: State) => {
    setAnswers(answers.map((answer) => (selected.includes(answer.id) ? { ...answer, state: next } : answer)))
    setSelected([])
  }
  return { answers, shown, selected, setSelected, search, setSearch, state, setState, sort, setSort, mark }
}

type Answers = ReturnType<typeof useAnswers>

function AnswerTable({ shown, selected, setSelected, sort, setSort, scale }: Answers & { scale: ScaleName }) {
  const head = (by: SortBy) => ({
    sorted: sort.by === by ? (sort.down ? ('descending' as const) : ('ascending' as const)) : null,
    onSort: () => {
      setSort({ by, down: sort.by === by ? !sort.down : true })
    },
  })
  return (
    <Table label="Answers">
      <thead>
        <tr>
          <SortHead {...head('time')}>Time</SortHead>
          <SortHead {...head('mood')}>Mood</SortHead>
          <th scope="col">Status</th>
          <th scope="col">Station</th>
          <th scope="col">Note</th>
        </tr>
      </thead>
      <tbody>
        {shown.map((answer) => (
          <tr key={answer.id} data-selected={selected.includes(answer.id)}>
            <td>
              <Choice
                kind="many"
                name="answers"
                checked={selected.includes(answer.id)}
                onChange={(checked) => {
                  setSelected(
                    checked ? [...selected, answer.id] : selected.filter((other) => other !== answer.id),
                  )
                }}
              >
                {answer.time}
              </Choice>
            </td>
            <td>
              <span className="gallery-mood">
                <span style={{ background: scaleColour(scale, answer.mood / 100) }} />
                {answer.mood}
              </span>
            </td>
            <td>
              <Badge kind={STATES[answer.state].kind} icon={STATES[answer.state].icon}>
                {STATES[answer.state].label}
              </Badge>
            </td>
            <td>{answer.station}</td>
            <td>{answer.note}</td>
          </tr>
        ))}
      </tbody>
    </Table>
  )
}

function Toolbar(answers: Answers) {
  const [asking, setAsking] = useState(false)
  const none = answers.selected.length === 0
  return (
    <>
      <div className="gallery-tools">
        <SearchInput
          aria-label="Search answers"
          placeholder="Search"
          value={answers.search}
          onChange={(event) => {
            answers.setSearch(event.target.value)
          }}
        />
        <Select
          aria-label="Status"
          value={answers.state}
          onChange={(event) => {
            answers.setState(event.target.value as State | 'all')
          }}
        >
          <option value="all">All</option>
          {Object.entries(STATES).map(([value, { label }]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </Select>
      </div>
      <div className="gallery-row">
        <span>{answers.selected.length} selected</span>
        <Button
          size="small"
          kind="primary"
          icon="check"
          disabled={none}
          onClick={() => {
            answers.mark('approved')
          }}
        >
          Approve
        </Button>
        <Button
          size="small"
          icon="archive"
          disabled={none}
          onClick={() => {
            setAsking(true)
          }}
        >
          Set aside
        </Button>
      </div>
      {asking && (
        <ConfirmDialog
          title="Set these answers aside?"
          confirmLabel="Set aside"
          confirmIcon="archive"
          cancelLabel="Cancel"
          onConfirm={() => {
            answers.mark('aside')
            setAsking(false)
          }}
          onCancel={() => {
            setAsking(false)
          }}
        >
          They no longer appear on the map. The download still includes them, and you can undo this.
        </ConfirmDialog>
      )}
    </>
  )
}

/** The page of a project where its owner looks through the answers. */
export function AnswersPage({ scale }: { scale: ScaleName }) {
  const answers = useAnswers()
  const count = (state: State) => answers.answers.filter((answer) => answer.state === state).length
  return (
    <main className="gallery-page">
      <h1>
        <ProjectName slanted="wohl">Opti</ProjectName>
      </h1>
      <Navigation
        label="Project"
        items={PAGES.map(({ label, icon }) => ({
          href: window.location.hash,
          label,
          icon,
          current: label === 'Answers',
        }))}
      />
      <Card
        title="Answers"
        actions={
          <Button size="small" icon="download">
            Download
          </Button>
        }
      >
        <dl className="gallery-stats">
          {Object.entries(STATES).map(([state, { label }]) => (
            <div key={state}>
              <dt>{label}</dt>
              <dd>{count(state as State)}</dd>
            </div>
          ))}
        </dl>
        <Toolbar {...answers} />
        {answers.shown.length > 0 ? (
          <AnswerTable {...answers} scale={scale} />
        ) : (
          <Empty title="Nothing found" icon="search">
            Try another word, or show every status.
          </Empty>
        )}
      </Card>
    </main>
  )
}
