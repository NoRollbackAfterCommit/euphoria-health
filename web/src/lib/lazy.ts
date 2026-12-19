import { lazy, type ComponentType } from 'react'

/** Code-split a named page export: `const Queue = lazyPage(() => import('./pages/Queue'), 'Queue')`. */
export const lazyPage = <K extends string, M extends Record<K, ComponentType>>(load: () => Promise<M>, name: K) =>
  lazy(async () => ({ default: (await load())[name] }))
