from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="EH_", env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://postgres@localhost:5432/euphoria"
    jwt_secret: str = "dev-only-change-me"
    jwt_ttl_minutes: int = 60 * 12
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
    # Local model gateway: "stub" (deterministic, no model) or "ollama".
    ai_backend: str = "stub"
    ollama_url: str = "http://localhost:11434"
    ollama_model: str = "gemma3:4b"

    @property
    def is_dev(self) -> bool:
        return self.env.strip().lower() == "dev"

    @property
    def otp_rate_limited(self) -> bool:
        return (not self.is_dev) if self.otp_rate_limit is None else self.otp_rate_limit


settings = Settings()
