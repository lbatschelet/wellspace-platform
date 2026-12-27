import type { Question, QuestionOf, Text } from '@wellspace/api'
import type { ComponentType } from 'react'

import { BlockEditor } from '../block/editor'
import { ChoiceEditor } from '../choice/editor'
import { InfluenceEditor } from '../influence/editor'
import { PhotoEditor } from '../photo/editor'
import { PicturesEditor } from '../pictures/editor'
import { SliderEditor } from '../slider/editor'
import { RankingEditor } from '../ranking/editor'
import { ScaleEditor } from '../scale/ScaleEditor'
import { SpotsEditor } from '../spots/editor'
import { TextEditor } from '../text/editor'
import { VoiceEditor } from '../voice/editor'
import type { EditorProps } from './types'
import { t } from './words'

interface TypeInfo {
  name: string
  about: string
  Editor: ComponentType<EditorProps<Question>>
  create: (key: string, label: Text) => Question
}

function info<Type extends Question['type']>(
  name: string,
  about: string,
  Editor: ComponentType<EditorProps<QuestionOf<Type>>>,
  settings: Omit<QuestionOf<Type>, 'key' | 'label' | 'help' | 'about_person' | 'retired'>,
): TypeInfo {
  return {
    name,
    about,
    Editor: Editor as unknown as TypeInfo['Editor'],
    create: (key, label) =>
      ({
        key,
        label,
        help: {},
        about_person: false,
        retired: false,
        ...settings,
      }) as unknown as QuestionOf<Type>,
  }
}

/** What the studio knows about each type. The compiler complains when one is missing here. */
export const QUESTION_TYPES: Record<Question['type'], TypeInfo> = {
  slider: info(t('Slider'), t('A scale between two ends'), SliderEditor, {
    type: 'slider',
    min: 0,
    max: 100,
    // 21 steps. With about 100, more people stay where a handle stands: doi.org/10.1177/0894439318755336
    step: 5,
    low: {},
    high: {},
  }),
  steps: info(t('Labelled scale'), t('Steps with names, from one end to the other'), ScaleEditor, {
    type: 'steps',
    options: [],
    unsure: null,
  }),
  block: info(
    t('Question block'),
    t('Several statements on the same scale, one after the other'),
    BlockEditor,
    { type: 'block', options: [], unsure: null, statements: [], random: false },
  ),
  choice: info(t('Multiple choice'), t('One or several answers from a list'), ChoiceEditor, {
    type: 'choice',
    multiple: false,
    options: [],
    other: null,
  }),
  influence: info(t('Influence'), t('Tick what matters, then rate it'), InfluenceEditor, {
    type: 'influence',
    options: [],
    low: {},
    high: {},
  }),
  pictures: info(t('Picture choice'), t('Choose one of two to four pictures'), PicturesEditor, {
    type: 'pictures',
    options: [],
    captions: false,
    random: true,
  }),
  ranking: info(t('Ranking'), t('Tap what comes first, second and third'), RankingEditor, {
    type: 'ranking',
    options: [],
    places: 3,
    random: true,
  }),
  spots: info(t('Spots on the map'), t('Point at spots in the 3D place, and say why'), SpotsEditor, {
    type: 'spots',
    most: 3,
    reasons: true,
    max_length: 500,
  }),
  text: info(t('Text'), t('An open answer'), TextEditor, { type: 'text', rows: 3, max_length: 1000 }),
  photo: info(t('Photo'), t('A photo, or words instead'), PhotoEditor, { type: 'photo', max_length: 1000 }),
  voice: info(t('Voice memo'), t('A voice memo, or words instead'), VoiceEditor, {
    type: 'voice',
    max_length: 1000,
    max_seconds: 120,
  }),
}
