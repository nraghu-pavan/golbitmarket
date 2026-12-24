"""SMTP delivery for verification and password-recovery links."""
from __future__ import annotations

import smtplib
import logging
from email.message import EmailMessage

from . import config

logger = logging.getLogger(__name__)


class EmailDeliveryError(RuntimeError):
    pass


def send_account_link(to_email: str, subject: str, url: str, action: str) -> None:
    if not config.SMTP_HOST or not config.SMTP_FROM:
        if config.DEV_EMAIL_LINKS:
            logger.warning("Development-only %s link for %s: %s", action, to_email, url)
            return
        raise EmailDeliveryError("Email delivery is not configured. Set SMTP_HOST and SMTP_FROM.")

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = config.SMTP_FROM
    message["To"] = to_email
    message.set_content(
        f"Use the following link to {action}:\n\n{url}\n\n"
        "If you did not request this, you can ignore this message."
    )
    try:
        if config.SMTP_USE_SSL:
            with smtplib.SMTP_SSL(config.SMTP_HOST, config.SMTP_PORT, timeout=15) as smtp:
                _deliver(smtp, message)
        else:
            with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=15) as smtp:
                if config.SMTP_USE_TLS:
                    smtp.starttls()
                _deliver(smtp, message)
    except (OSError, smtplib.SMTPException) as exc:
        raise EmailDeliveryError("Could not send the email. Check the SMTP configuration.") from exc


def _deliver(smtp: smtplib.SMTP, message: EmailMessage) -> None:
    if config.SMTP_USERNAME:
        smtp.login(config.SMTP_USERNAME, config.SMTP_PASSWORD)
    smtp.send_message(message)
