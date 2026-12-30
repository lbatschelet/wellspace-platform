import './offline'

import '@testing-library/jest-dom/vitest'

import { cleanup } from '@testing-library/react'
import { afterEach } from 'vitest'

afterEach(cleanup)

// The simulated browser cannot keep a finger on the element where it began.
Element.prototype.setPointerCapture = () => undefined

// Nor can it scroll.
Element.prototype.scrollIntoView = () => undefined

// The simulated browser has no modal windows.
HTMLDialogElement.prototype.showModal = function () {
  this.open = true
}
HTMLDialogElement.prototype.close = function () {
  this.open = false
}
