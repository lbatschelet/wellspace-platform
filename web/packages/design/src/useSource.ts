import { useCallback } from 'react'

/** Shows or plays what is only in the browser's memory, and lets go of it afterwards. */
export function useSource(content: Blob) {
  return useCallback(
    // Uses only what pictures and players both have.
    (element: HTMLImageElement & HTMLAudioElement) => {
      const address = URL.createObjectURL(content)
      element.src = address
      return () => {
        URL.revokeObjectURL(address)
      }
    },
    [content],
  )
}
