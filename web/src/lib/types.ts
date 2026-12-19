/** API shapes shared by several modules. */

/** Patient summary as the module APIs return it. */
export type Patient = { id: string; name: string; age: number | null; sex?: string | null; mrn?: string | null; language?: string | null }

/** `{ id, name }` option lists (wards, organisms, antibiotics, ...). */
export type IdName = { id: string; name: string }

/** Latest `core.approval` row as module APIs return it. */
export type Approval = { decision: string; reason: string | null; decided_at: string; by: string }
