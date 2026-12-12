"""SMTP transport for customer-facing transactional messages only."""

import smtplib
import ssl
from email.message import EmailMessage
from functools import lru_cache
from typing import Literal

from pydantic import EmailStr, Field, SecretStr, TypeAdapter, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict


class EmailConfigurationError(RuntimeError):
    pass


class EmailDeliveryError(RuntimeError):
    pass


class EmailSettings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore")

    SMTP_HOST: str = ""
    SMTP_PORT: int = Field(default=587, ge=1, le=65535)
    SMTP_SECURITY: Literal["starttls", "ssl"] = "starttls"
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: SecretStr = SecretStr("")
    SMTP_FROM_EMAIL: EmailStr | None = None
    SMTP_TIMEOUT_SECONDS: int = Field(default=10, ge=1, le=60)
    OTP_SECRET_KEY: SecretStr = SecretStr("")
    OTP_TTL_SECONDS: int = Field(default=600, ge=60, le=1800)
    OTP_RESEND_SECONDS: int = Field(default=60, ge=30, le=600)
    OTP_MAX_SENDS_PER_HOUR: int = Field(default=10, ge=1, le=50)
    OTP_MAX_ATTEMPTS: int = Field(default=10, ge=1, le=20)
    OTP_IP_REQUESTS_PER_HOUR: int = Field(default=60, ge=1, le=500)
    OTP_IP_VERIFICATIONS_PER_HOUR: int = Field(default=200, ge=1, le=1000)

    def require_delivery(self) -> None:
        if not all((self.SMTP_HOST, self.SMTP_USERNAME,
                    self.SMTP_PASSWORD.get_secret_value(), self.SMTP_FROM_EMAIL)):
            raise EmailConfigurationError("Email delivery is not configured. Contact support.")

    def otp_secret(self) -> bytes:
        secret = self.OTP_SECRET_KEY.get_secret_value()
        if len(secret) < 32:
            raise EmailConfigurationError("Email verification is not configured. Contact support.")
        return secret.encode()


@lru_cache
def get_email_settings() -> EmailSettings:
    try:
        return EmailSettings()
    except ValidationError as exc:
        raise EmailConfigurationError("Email configuration is invalid. Contact support.") from exc


def send_email(recipient: str, subject: str, body: str) -> None:
    settings = get_email_settings()
    settings.require_delivery()
    try:
        destination = str(TypeAdapter(EmailStr).validate_python(recipient))
    except ValueError as exc:
        raise EmailDeliveryError("Invalid recipient address") from exc
    message = EmailMessage()
    message["From"] = str(settings.SMTP_FROM_EMAIL)
    message["To"] = destination
    message["Subject"] = subject
    message.set_content(body)
    context = ssl.create_default_context()
    try:
        if settings.SMTP_SECURITY == "ssl":
            client = smtplib.SMTP_SSL(
                settings.SMTP_HOST, settings.SMTP_PORT,
                timeout=settings.SMTP_TIMEOUT_SECONDS, context=context,
            )
        else:
            client = smtplib.SMTP(
                settings.SMTP_HOST, settings.SMTP_PORT,
                timeout=settings.SMTP_TIMEOUT_SECONDS,
            )
        with client:
            if settings.SMTP_SECURITY == "starttls":
                client.starttls(context=context)
            client.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD.get_secret_value())
            refused = client.send_message(message)
            if refused:
                raise EmailDeliveryError("Mail server refused the recipient")
    except (smtplib.SMTPException, OSError) as exc:
        raise EmailDeliveryError("Mail server could not accept the email") from exc
