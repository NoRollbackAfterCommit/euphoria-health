from pydantic_settings import BaseSettings, SettingsConfigDict

# Switchable product modules, in display order. Platform (shell, administration) and auth are always on.
MODULES = ("reports", "claims", "aftercare", "scribe", "infection", "physio", "eldercare")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="EH_", env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://postgres@localhost:5432/euphoria"
    jwt_secret: str = "dev-only-change-me-use-a-long-random-secret"  # >= 32 bytes (HS256); set EH_JWT_SECRET in prod
    jwt_ttl_minutes: int = 60 * 12
    # Where this server runs: "hospital" (default; the hospital's own server, nothing leaves its network) or "cloud"
    # (a hosted staging or demo server). Sign-in and the shell only claim "nothing leaves the hospital" for "hospital".
    deployment: str = "hospital"
    # "dev" (default) or "prod". Only in dev is the fixed code below accepted as well as the real one.
    env: str = "dev"
    # Development only: this code always signs in (demos, tests, e2e, the mobile app). Rejected when env != "dev".
    dev_otp_code: str = "123456"
    # One-time sign-in codes (see app/modules/auth.py and README "Sign-in codes by SMS").
    otp_ttl_seconds: int = 300
    otp_max_attempts: int = 5
    otp_resend_seconds: int = 30
    otp_max_per_hour: int = 5
    # Request rate limits: None = on outside dev, off in dev (so repeated demo sign-ins keep working).
    otp_rate_limit: bool | None = None
    # SMS delivery: "console" (logs the code), "msg91" or "twilio". Keys come from the environment only.
    sms_provider: str = "console"
    sms_country_code: str = "91"  # prefixed to 10-digit numbers
    sms_timeout_seconds: float = 10.0
    msg91_auth_key: str = ""
    msg91_template_id: str = ""  # DLT-approved OTP template with a ##OTP## variable
    msg91_sender_id: str = ""
    msg91_url: str = "https://control.msg91.com/api/v5/otp"
    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    twilio_from: str = ""  # sender number (E.164) or messaging service SID (MG...)
    twilio_url: str = "https://api.twilio.com/2010-04-01"
    # Email delivery for email logins: "console" (logs the code) or "smtp".
    email_provider: str = "console"
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = ""
    smtp_starttls: bool = True
    cors_origins: str = "*"
    # Modules this customer has: "all" or a comma list such as "reports,claims". Disabled modules are not mounted.
    modules: str = "all"
    # Background worker (python -m app.worker): seconds between ticks.
    worker_interval_seconds: float = 60.0
    # Outbox (queued WhatsApp / SMS / push in core.notification) delivered by the worker: "console" logs them.
    outbox_provider: str = "console"
    # Local model gateway: "stub" (deterministic, no model) or "ollama".
    ai_backend: str = "stub"
    ollama_url: str = "http://localhost:11434"
    ollama_model: str = "gemma3:4b"
    # Local engines (docs/AI.md). Each falls back to its stub when the real backend is off or unreachable.
    ai_timeout_seconds: float = 120.0
    ai_retries: int = 1  # extra attempts on a connection error or 5xx
    doc_backend: str = "stub"  # stub | ollama_vision | paddleocr
    doc_model: str = "gemma3:4b"  # Ollama multimodal model for ollama_vision
    paddleocr_url: str = "http://localhost:8080"  # PaddleX OCR serving (POST /ocr)
    doc_min_confidence: float = 0.85  # fields below this are flagged "check this"
    stt_backend: str = "stub"  # stub | whisper
    whisper_url: str = "http://localhost:8001"  # faster-whisper-server / speaches (OpenAI-compatible)
    whisper_model: str = "Systran/faster-whisper-small"
    tts_backend: str = "stub"  # stub | http
    tts_url: str = "http://localhost:5002/tts"  # AI4Bharat Indic-TTS style server
    tts_gender: str = "female"
    media_dir: str = "var/media"  # synthesised audio is written here and served by the API
    # Clinical library (docs/LIBRARY.md). The worker checks sources for new releases only when library_sync is on.
    library_sync: str = "off"  # on | off
    library_feed_url: str = ""  # central pack feed (https://.../api/library/feed); empty = this server publishes its own packs
    library_packs_dir: str = ""  # default backend/library/packs
    library_check_hours: int = 24  # how often the pack feed (and sources without their own cadence) is checked
    library_timeout_seconds: float = 30.0
    # Starter catalogue: every library item is adopted into each organisation's module catalogues (existing rows are kept;
    # python -m app.library adopt-all). Also applied to new organisations and to new items after a pack publish.
    library_auto_adopt: str = "on"  # on | off
    loinc_user: str = ""
    loinc_password: str = ""
    loinc_fhir_url: str = "https://fhir.loinc.org"
    who_icd_client_id: str = ""
    who_icd_client_secret: str = ""
    who_icd_token_url: str = "https://icdaccessmanagement.who.int/connect/token"
    who_icd_api_url: str = "https://id.who.int"
    mesh_api_url: str = "https://id.nlm.nih.gov/mesh"
    mesh_files_url: str = "https://nlmpubs.nlm.nih.gov/projects/mesh/MESH_FILES/xmlmesh"

    @property
    def is_dev(self) -> bool:
        return self.env.strip().lower() == "dev"

    @property
    def deployment_kind(self) -> str:
        """'cloud' or 'hospital'; anything unrecognised counts as hospital."""
        return "cloud" if self.deployment.strip().lower() == "cloud" else "hospital"

    @property
    def enabled_modules(self) -> list[str]:
        want = {m.strip().lower() for m in self.modules.split(",") if m.strip()}
        return list(MODULES) if not want or "all" in want else [m for m in MODULES if m in want]

    @property
    def library_sync_on(self) -> bool:
        return self.library_sync.strip().lower() in ("on", "true", "1", "yes")

    @property
    def library_auto_adopt_on(self) -> bool:
        return self.library_auto_adopt.strip().lower() in ("on", "true", "1", "yes")

    @property
    def otp_rate_limited(self) -> bool:
        return (not self.is_dev) if self.otp_rate_limit is None else self.otp_rate_limit


settings = Settings()
