/** Fetches a file and tells about every part of it that has arrived. Compressed files count with their full size. */
export async function fetchCounting(
  url: string,
  options: RequestInit,
  onBytes: (bytes: number) => void,
): Promise<Response> {
  const response = await fetch(url, options)
  const counter = new TransformStream<Uint8Array, Uint8Array>({
    transform(part, passedOn) {
      onBytes(part.byteLength)
      passedOn.enqueue(part)
    },
  })
  return new Response(response.body?.pipeThrough(counter), response)
}
