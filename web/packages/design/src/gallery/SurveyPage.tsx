import { type MouseEvent, useState } from 'react'

import {
  Button,
  Dialog,
  IconButton,
  LanguagePicker,
  Notice,
  ProjectName,
  Scale,
  scaleColour,
  type ScaleName,
  Tray,
} from '..'
import desk from './place-desk.webp'
import phone from './place-phone.webp'
import { QuestionsDialog } from './QuestionsDialog'
import { type Language, LANGUAGES, TEXTS } from './texts'

interface Spot {
  x: number
  y: number
  /** Null until the first question is answered. */
  mood: number | null
}

const OTHERS: Spot[] = [
  { x: 47, y: 47, mood: 0.85 },
  { x: 38, y: 63, mood: 0.7 },
  { x: 56, y: 71, mood: 1 },
  { x: 43, y: 34, mood: 0.2 },
]

type Step = 'look' | 'place' | 'answer' | 'about'

interface PartProps {
  language: Language
  setStep: (step: Step) => void
}

function TopRight({
  language,
  setLanguage,
  setStep,
}: PartProps & { setLanguage: (language: Language) => void }) {
  const text = TEXTS[language]
  return (
    <div className="gallery-corner" data-at="top-right">
      <Tray>
        <LanguagePicker
          label={text.language}
          languages={LANGUAGES}
          value={language}
          onChange={(code) => {
            setLanguage(code === 'de' ? 'de' : 'en')
          }}
        />
        <IconButton
          icon="info"
          kind="quiet"
          label={text.about}
          onClick={() => {
            setStep('about')
          }}
        />
      </Tray>
    </div>
  )
}

function BottomLeft({
  language,
  step,
  setStep,
  saved,
  scale,
}: PartProps & { step: Step; saved: boolean; scale: ScaleName }) {
  const text = TEXTS[language]
  return (
    <div className="gallery-corner" data-at="bottom-left">
      {saved && step === 'look' && <Notice kind="success">{text.saved}</Notice>}
      {step === 'place' && <Notice icon="tap">{text.tap}</Notice>}
      {step === 'place' ? (
        <Button
          size="large"
          icon="close"
          onClick={() => {
            setStep('look')
          }}
        >
          {text.cancel}
        </Button>
      ) : (
        <Button
          size="large"
          kind="primary"
          icon="pinAdd"
          onClick={() => {
            setStep('place')
          }}
        >
          {text.add}
        </Button>
      )}
      <Tray direction="column">
        <Scale label={text.mood} scale={scale} low={text.low} high={text.high} />
      </Tray>
    </div>
  )
}

function About({ language, setStep }: PartProps) {
  const text = TEXTS[language]
  return (
    <Dialog
      title={text.about}
      closeLabel={text.close}
      onClose={() => {
        setStep('look')
      }}
      footer={
        <Button
          kind="primary"
          icon="arrowRight"
          iconAt="end"
          onClick={() => {
            setStep('look')
          }}
        >
          {text.start}
        </Button>
      }
    >
      <p>{text.aboutText}</p>
    </Dialog>
  )
}

/** The controls of a survey above a picture of a running one. The picture stands in for the 3D view. */
export function SurveyPage({ scale }: { scale: ScaleName }) {
  const [language, setLanguage] = useState<Language>('en')
  const [step, setStep] = useState<Step>('look')
  const [spots, setSpots] = useState(OTHERS)
  const [saved, setSaved] = useState(false)
  const [draft, setDraft] = useState({ x: 50, y: 50 })
  const text = TEXTS[language]

  const place = (event: MouseEvent<HTMLButtonElement>) => {
    if (step !== 'place') return
    const box = event.currentTarget.getBoundingClientRect()
    const byMouse = event.detail > 0
    setDraft({
      x: byMouse ? ((event.clientX - box.left) / box.width) * 100 : 50,
      y: byMouse ? ((event.clientY - box.top) / box.height) * 100 : 50,
    })
    setStep('answer')
  }

  return (
    <main className="gallery-place" lang={language}>
      <button type="button" data-placing={step === 'place'} onClick={place} aria-label={text.place}>
        <picture>
          <source media="(max-width: 600px)" srcSet={phone} />
          <img src={desk} alt="" />
        </picture>
      </button>
      {[...spots, ...(step === 'answer' ? [{ ...draft, mood: null }] : [])].map((spot, index) => (
        <span
          key={index}
          className="gallery-spot"
          data-mine={spot.mood === null || undefined}
          style={{
            left: `${spot.x}%`,
            top: `${spot.y}%`,
            ['--spot' as string]: spot.mood === null ? 'var(--field)' : scaleColour(scale, spot.mood),
          }}
        />
      ))}

      <h1 className="gallery-corner" data-at="top-left">
        <ProjectName slanted="wohl" onPlace>
          Opti
        </ProjectName>
      </h1>
      <TopRight language={language} setLanguage={setLanguage} setStep={setStep} />
      <BottomLeft language={language} step={step} setStep={setStep} saved={saved} scale={scale} />

      {step === 'answer' && (
        <QuestionsDialog
          scale={scale}
          text={text}
          onClose={() => {
            setStep('look')
          }}
          onSave={(mood) => {
            setSpots([...spots, { ...draft, mood }])
            setSaved(true)
            setStep('look')
          }}
        />
      )}
      {step === 'about' && <About language={language} setStep={setStep} />}
    </main>
  )
}
