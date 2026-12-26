/** What Android phones and computers write, and what iPhones write. The server reads no other. */
const FORMATS = ['audio/webm;codecs=opus', 'audio/mp4']
/** Half a megabyte per minute. Enough for voices. */
const BITS_PER_SECOND = 64_000

/** In which format this browser can record. Without one it cannot: old ones, and all of them at unsafe addresses. */
export function soundFormat(): string | undefined {
  if (!('mediaDevices' in navigator && 'MediaRecorder' in window)) return undefined
  return FORMATS.find((name) => MediaRecorder.isTypeSupported(name))
}

export interface Recording {
  stop: () => void
  /** Comes when it was stopped, by whomever: a call may come in, or the phone may be locked. */
  sound: Promise<Blob>
}

/** Rejects if the browser gives no microphone. */
export async function record(mimeType: string, longest: number): Promise<Recording> {
  const microphone = await navigator.mediaDevices.getUserMedia({ audio: true })
  const recorder = new MediaRecorder(microphone, {
    mimeType,
    audioBitsPerSecond: BITS_PER_SECOND,
  })
  const stop = () => {
    if (recorder.state !== 'inactive') recorder.stop()
  }
  const sound = new Promise<Blob>((resolve) => {
    const pieces: Blob[] = []
    const limit = setTimeout(stop, longest * 1000)
    recorder.ondataavailable = (event) => {
      pieces.push(event.data)
    }
    recorder.onstop = () => {
      clearTimeout(limit)
      // Otherwise the phone goes on showing that somebody listens.
      for (const track of microphone.getTracks()) track.stop()
      resolve(new Blob(pieces, { type: recorder.mimeType }))
    }
  })
  recorder.start()
  return { stop, sound }
}
