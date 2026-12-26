import { fireEvent, render, screen } from '@testing-library/react'
import { beforeAll, expect, it, vi } from 'vitest'

import {
  Empty,
  ProjectName,
  Badge,
  Button,
  Choice,
  ChoiceList,
  ConfirmDialog,
  Dialog,
  Field,
  IconButton,
  LanguagePicker,
  Navigation,
  Notice,
  LoadingBar,
  Progress,
  RatedChoice,
  Scale,
  SchemePicker,
  Segments,
  Select,
  Slider,
  SortHead,
  Switch,
} from '.'

// The simulated browser has no modal windows. The gallery's test opens them in a real one.
beforeAll(() => {
  HTMLDialogElement.prototype.showModal = function () {
    this.open = true
  }
  HTMLDialogElement.prototype.close = function () {
    this.open = false
  }
})

const slider = { label: 'Mood', min: 0, max: 100, step: 1, low: 'bad', high: 'good' }

it('shows an untouched slider in the middle without reporting a value', () => {
  const onChange = vi.fn()
  render(<Slider {...slider} value={null} onChange={onChange} />)
  expect(screen.getByRole('slider', { name: 'Mood' })).toHaveValue('50')
  expect(onChange).not.toHaveBeenCalled()
})

it('counts a tap on the middle of a slider as an answer', () => {
  const onChange = vi.fn()
  render(<Slider {...slider} value={null} onChange={onChange} />)
  fireEvent.click(screen.getByRole('slider'))
  expect(onChange).toHaveBeenCalledWith(50)
})

it('reads an error out loud', () => {
  render(
    <Field label="Name" error="Please fill in">
      <input aria-label="Name" />
    </Field>,
  )
  expect(screen.getByRole('alert')).toHaveTextContent('Please fill in')
})

it('reports a ticked choice', () => {
  const onChange = vi.fn()
  render(
    <Choice kind="many" name="x" checked={false} onChange={onChange}>
      Shade
    </Choice>,
  )
  fireEvent.click(screen.getByRole('checkbox', { name: 'Shade' }))
  expect(onChange).toHaveBeenCalledWith(true)
})

it('keeps the steps of a scale in one column', () => {
  const { container } = render(
    <>
      <ChoiceList>a</ChoiceList>
      <ChoiceList inOrder>b</ChoiceList>
    </>,
  )
  const lists = [...container.querySelectorAll('.ws-choices')]
  expect(lists.map((list) => list.getAttribute('data-in-order'))).toEqual(['false', 'true'])
})

it('counts Enter on an untouched slider as an answer', () => {
  const onChange = vi.fn()
  render(<Slider {...slider} value={null} onChange={onChange} />)
  fireEvent.keyDown(screen.getByRole('slider'), { key: 'Enter' })
  expect(onChange).toHaveBeenCalledWith(50)
})

it('says that a slider has no answer yet, and what the answer is once it has one', () => {
  const { rerender } = render(<Slider {...slider} value={null} onChange={vi.fn()} />)
  expect(screen.getByRole('slider')).toHaveAttribute('aria-valuetext', '–')
  rerender(<Slider {...slider} value={80} onChange={vi.fn()} />)
  expect(screen.getByRole('slider')).toHaveAttribute('aria-valuetext', '80 (bad – good)')
})

it('shows the slider of a rated choice only once it is ticked', () => {
  const onCheck = vi.fn()
  const props = { ...slider, name: 'x', label: 'Shade', value: null, onChange: vi.fn(), onCheck }
  const { rerender } = render(<RatedChoice {...props} checked={false} />)
  expect(screen.queryByRole('slider')).toBeNull()
  fireEvent.click(screen.getByRole('checkbox', { name: 'Shade' }))
  expect(onCheck).toHaveBeenCalledWith(true)
  rerender(<RatedChoice {...props} checked />)
  expect(screen.getByRole('slider', { name: 'Shade' })).toBeVisible()
})

it('connects the hint of a field and says when it is required', () => {
  render(
    <Field label="Note" help="No names, please" required requiredLabel="required">
      <input aria-label="Note" />
    </Field>,
  )
  const field = screen.getByRole('group', { name: /^Note ?\(required\)$/ })
  expect(field).toHaveAccessibleDescription('No names, please')
})

it('does not send a form by accident', () => {
  render(
    <>
      <Button>Back</Button>
      <IconButton icon="close" label="Close" />
    </>,
  )
  expect(screen.getByRole('button', { name: 'Back' })).toHaveAttribute('type', 'button')
  expect(screen.getByRole('button', { name: 'Close' })).toHaveAttribute('type', 'button')
})

it('lets the owner of a dialog decide whether Escape and the close button really close it', () => {
  const onClose = vi.fn()
  render(
    <Dialog title="Your spot" closeLabel="Close" onClose={onClose} footer={<Button>Next</Button>}>
      Text
    </Dialog>,
  )
  const dialog = screen.getByRole('dialog', { name: 'Your spot' })
  expect(fireEvent(dialog, new Event('cancel', { cancelable: true }))).toBe(false)
  fireEvent.click(screen.getByRole('button', { name: 'Close' }))
  expect(onClose).toHaveBeenCalledTimes(2)
  expect(dialog).toHaveAttribute('open')
  expect(screen.getByRole('button', { name: 'Next' })).toBeVisible()
})

it('takes closing a confirmation as no', () => {
  const onConfirm = vi.fn()
  const onCancel = vi.fn()
  render(
    <ConfirmDialog
      title="Throw away?"
      confirmLabel="Throw away"
      cancelLabel="Keep"
      onConfirm={onConfirm}
      onCancel={onCancel}
    >
      Not sent yet.
    </ConfirmDialog>,
  )
  for (const button of screen.getAllByRole('button', { name: 'Keep' })) fireEvent.click(button)
  expect(onCancel).toHaveBeenCalledTimes(2)
  expect(onConfirm).not.toHaveBeenCalled()
  fireEvent.click(screen.getByRole('button', { name: 'Throw away' }))
  expect(onConfirm).toHaveBeenCalledOnce()
})

it('switches between segments, and between languages', () => {
  const onFloor = vi.fn()
  const onLanguage = vi.fn()
  const floors = [
    { value: '1', label: '1' },
    { value: '0', label: 'Ground' },
  ]
  const languages = [
    { code: 'de', name: 'Deutsch' },
    { code: 'en', name: 'English' },
  ]
  render(
    <>
      <Segments label="Floor" options={floors} value="1" onChange={onFloor} />
      <LanguagePicker label="Language" languages={languages} value="de" onChange={onLanguage} />
    </>,
  )
  expect(screen.getByRole('radio', { name: '1' })).toBeChecked()
  fireEvent.click(screen.getByRole('radio', { name: 'Ground' }))
  expect(onFloor).toHaveBeenCalledWith('0')
  fireEvent.change(screen.getByRole('combobox', { name: 'Language' }), { target: { value: 'en' } })
  expect(onLanguage).toHaveBeenCalledWith('en')
})

it('tells the state of a switch, a page, a sorted column and the progress in words', () => {
  const onChange = vi.fn()
  const onSort = vi.fn()
  render(
    <>
      <Switch label="Kiosk" checked={false} onChange={onChange} />
      <Navigation label="Project" items={[{ href: '#a', label: 'Answers', current: true }]} />
      <Progress label="Question 2 of 4" value={2} max={4} />
      <table>
        <thead>
          <tr>
            <SortHead sorted="descending" onSort={onSort}>
              Time
            </SortHead>
          </tr>
        </thead>
      </table>
    </>,
  )
  fireEvent.click(screen.getByRole('switch', { name: 'Kiosk' }))
  expect(onChange).toHaveBeenCalledWith(true)
  expect(screen.getByRole('link', { name: 'Answers' })).toHaveAttribute('aria-current', 'page')
  expect(screen.getByRole('progressbar', { name: 'Question 2 of 4' })).toHaveAttribute('aria-valuenow', '2')
  expect(screen.getByRole('columnheader')).toHaveAttribute('aria-sort', 'descending')
  fireEvent.click(screen.getByRole('button', { name: 'Time' }))
  expect(onSort).toHaveBeenCalledOnce()
})

it('reads out a legend, and one answer on it', () => {
  const props = { label: 'Mood', scale: 'default', low: 'bad', high: 'good' } as const
  const { rerender } = render(<Scale {...props} />)
  expect(screen.getByRole('img', { name: 'Mood. bad – good' })).toBeVisible()
  rerender(<Scale {...props} at={0.8} />)
  expect(screen.getByRole('img', { name: 'Mood. 80 / 100. bad – good' })).toBeVisible()
})

it('keeps a select a real select', () => {
  render(
    <Select aria-label="Status">
      <option>All</option>
    </Select>,
  )
  expect(screen.getByRole('combobox', { name: 'Status' })).toHaveValue('All')
})

it('takes a ready scheme, or makes one from any colour', () => {
  const onChange = vi.fn()
  const schemes = [
    { label: 'Lake', field: '#2166ac', onField: '#ffffff' },
    { label: 'Sun', field: '#ffd21f', onField: '#111111' },
  ]
  render(
    <SchemePicker
      label="Colours"
      schemes={schemes}
      customLabel="Own colour"
      value={{ field: '#2166ac', onField: '#ffffff' }}
      onChange={onChange}
    />,
  )
  expect(screen.getByRole('radio', { name: 'Lake' })).toBeChecked()
  fireEvent.click(screen.getByRole('radio', { name: 'Sun' }))
  expect(onChange).toHaveBeenLastCalledWith({ field: '#ffd21f', onField: '#111111' })
  fireEvent.input(screen.getByLabelText('Own colour'), { target: { value: '#f0f0a0' } })
  expect(onChange).toHaveBeenLastCalledWith({ field: '#f0f0a0', onField: '#000000' })
})

it('shows pictures beside the words, never instead of them', () => {
  const { container } = render(
    <>
      <Button icon="arrowRight" iconAt="end">
        Next
      </Button>
      <Navigation label="Project" items={[{ href: '#a', label: 'Places', current: true, icon: 'place' }]} />
      <Badge icon="clock">Waiting</Badge>
      <Notice icon="tap">Tap the spot</Notice>
    </>,
  )
  expect(screen.getByRole('button', { name: 'Next' })).toHaveAttribute('data-icon-at', 'end')
  expect(screen.getByRole('link', { name: 'Places' })).toBeVisible()
  expect(container.querySelectorAll('svg')).toHaveLength(4)
  for (const icon of container.querySelectorAll('svg')) expect(icon).toHaveAttribute('aria-hidden', 'true')
})

it('counts neither other keys nor a second Enter as an answer', () => {
  const onChange = vi.fn()
  const { rerender } = render(<Slider {...slider} value={null} onChange={onChange} />)
  fireEvent.keyDown(screen.getByRole('slider'), { key: 'Tab' })
  rerender(<Slider {...slider} value={50} onChange={onChange} />)
  fireEvent.keyDown(screen.getByRole('slider'), { key: 'Enter' })
  expect(onChange).not.toHaveBeenCalled()
})

it('names a project of one word, a column that is not sorted, and an empty list', () => {
  render(
    <>
      <ProjectName>Zürich</ProjectName>
      <Empty title="No places yet">Add one.</Empty>
      <Empty title="No people yet" icon="plus">
        Add one.
      </Empty>
      <table>
        <thead>
          <tr>
            <SortHead sorted={null} onSort={vi.fn()}>
              Time
            </SortHead>
          </tr>
        </thead>
      </table>
    </>,
  )
  expect(screen.getAllByText('Zürich')).toHaveLength(2)
  const icon = (title: string) =>
    screen.getByRole('heading', { name: title }).parentElement?.querySelector('svg')
  expect(icon('No places yet')).toBeNull()
  expect(icon('No people yet')).toBeInTheDocument()
  expect(screen.getByRole('columnheader')).toHaveAttribute('aria-sort', 'none')
})

it('shows how much has been loaded', () => {
  render(<LoadingBar label="Loading the place" part={0.426} />)
  const bar = screen.getByRole('progressbar', { name: 'Loading the place' })
  expect(bar).toHaveAttribute('aria-valuenow', '43')
  expect(bar.firstElementChild).toHaveStyle({ width: '42.6%' })
})
