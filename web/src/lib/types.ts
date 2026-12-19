/** API shapes shared by several modules. */

/** Patient summary as the module APIs return it. */
export type Patient = { id: string; name: string; age: number | null; sex?: string | null; mrn?: string | null; language?: string | null }
