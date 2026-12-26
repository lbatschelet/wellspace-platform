/** What the app remembers between two openings of the page. */
export interface Memory {
  read(name: string): unknown
  write(name: string, value: unknown): void
}

/** For shared tablets: forgets everything with the page. */
export function forgetful(): Memory {
  const values = new Map<string, unknown>()
  return {
    read: (name) => values.get(name) ?? null,
    write: (name, value) => {
      values.set(name, value)
    },
  }
}

/** For people's own devices. Falls back to forgetting where the browser forbids storing. */
export function lasting(prefix: string, storage: Storage): Memory {
  const fallback = forgetful()
  const onlyHere = new Set<string>()
  return {
    read(name) {
      if (onlyHere.has(name)) return fallback.read(name)
      try {
        const text = storage.getItem(prefix + name)
        return text === null ? fallback.read(name) : (JSON.parse(text) as unknown)
      } catch {
        return fallback.read(name)
      }
    },
    write(name, value) {
      fallback.write(name, value)
      try {
        storage.setItem(prefix + name, JSON.stringify(value))
        onlyHere.delete(name)
      } catch {
        // Private windows and full storage: the answer is still kept until the page closes.
        onlyHere.add(name)
      }
    },
  }
}
