import { useState } from 'react'

const UNSET = Symbol('unset')

/**
 * Re-initialise local state whenever `deps` change (and on the first render), e.g. a form seeded from server data.
 * Runs during render (React's "adjust state when a prop changes" pattern), so there is no extra effect pass.
 */
export function useResetOn(deps: readonly unknown[], reset: () => void) {
  const [prev, setPrev] = useState<readonly unknown[] | typeof UNSET>(UNSET)
  if (prev === UNSET || prev.some((d, i) => !Object.is(d, deps[i]))) {
    setPrev(deps)
    reset()
  }
}
