import { module as aftercare } from './aftercare'
import { module as claims } from './claims'
import { module as eldercare } from './eldercare'
import { module as infection } from './infection'
import { module as physio } from './physio'
import { module as platform } from './platform'
import { module as reports } from './reports'
import { module as scribe } from './scribe'
import type { ModuleDef, ModuleKey } from './types'

/** Order shown in the rail. */
export const MODULES: ModuleDef[] = [platform, reports, claims, aftercare, scribe, infection, physio, eldercare]
export const moduleByKey = Object.fromEntries(MODULES.map((m) => [m.key, m])) as Record<ModuleKey, ModuleDef>
