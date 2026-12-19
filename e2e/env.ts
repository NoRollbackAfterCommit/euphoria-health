/** Ports and database for the e2e run. Override with environment variables. */
export const API_PORT = Number(process.env.E2E_API_PORT ?? 8021)
export const WEB_PORT = Number(process.env.E2E_WEB_PORT ?? 5191)
export const API_URL = `http://localhost:${API_PORT}`
export const WEB_URL = `http://localhost:${WEB_PORT}`
export const DATABASE_URL = process.env.EH_DATABASE_URL ?? 'postgresql+psycopg://postgres@localhost:5432/euphoria_e2e'
export const PYTHON = process.env.E2E_PYTHON ?? '.venv/bin/python'

/** Demo personas (sign-in code 123456 in development). */
export const PERSONAS = {
  admin: '9000000000', // every staff role
  soma: '9000000005', // Soma Dutta, insurance desk
} as const
export type Persona = keyof typeof PERSONAS
export const authFile = (p: Persona) => `.auth/${p}.json`
