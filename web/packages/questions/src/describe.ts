import type { Question } from '@wellspace/api'

type Say = (text: Record<string, string>) => string

function labelOf(question: Extract<Question, { options: unknown }>, key: string, say: Say): string {
  const option = question.options.find((entry) => entry.key === key)
  return option ? say(option.label) : key
}

function signed(value: number): string {
  return value > 0 ? `+${value}` : String(value)
}

/** A stored answer in words, for lists and for reading other people's answers. */
export function describe(question: Question, value: unknown, say: Say): string {
  switch (question.type) {
    case 'slider':
    case 'text':
      return String(value)
    case 'choice': {
      const { options, other } = value as { options: string[]; other: string | null }
      return [...options.map((key) => labelOf(question, key, say)), ...(other === null ? [] : [other])].join(
        ', ',
      )
    }
    case 'influence':
      return Object.entries(value as Record<string, number>)
        .map(([key, rating]) => `${labelOf(question, key, say)} ${signed(rating)}`)
        .join(', ')
  }
}
