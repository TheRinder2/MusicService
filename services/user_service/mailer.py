import logging
import smtplib
from email.message import EmailMessage

from config import settings


logger = logging.getLogger(__name__)


# Mail delivery is intentionally isolated so auth flows can keep a stable API when transport changes later.
class Mailer:
    def send_password_reset_email(self, *, to_email: str, display_name: str, reset_url: str) -> bool:
        if not settings.mail_enabled:
            return False

        message = EmailMessage()
        message["Subject"] = "BeatQuest password reset"
        message["From"] = f"{settings.mail_from_name} <{settings.mail_from_email}>"
        message["To"] = to_email
        message.set_content(
            "\n".join(
                [
                    f"Hi {display_name},",
                    "",
                    "We received a request to reset your BeatQuest password.",
                    f"Open this link to choose a new password: {reset_url}",
                    "",
                    "If you did not request this, you can ignore this email.",
                ]
            )
        )
        message.add_alternative(
            (
                f"<p>Hi {display_name},</p>"
                "<p>We received a request to reset your BeatQuest password.</p>"
                f"<p><a href=\"{reset_url}\">Reset your password</a></p>"
                "<p>If you did not request this, you can ignore this email.</p>"
            ),
            subtype="html",
        )

        try:
            with self._open_client() as client:
                client.send_message(message)
        except Exception:
            logger.exception("Failed to send password reset email to %s", to_email)
            return False
        return True

    def _open_client(self):
        if settings.mail_use_ssl:
            client = smtplib.SMTP_SSL(settings.mail_host, settings.mail_port, timeout=settings.mail_timeout_seconds)
        else:
            client = smtplib.SMTP(settings.mail_host, settings.mail_port, timeout=settings.mail_timeout_seconds)

        if settings.mail_use_tls and not settings.mail_use_ssl:
            client.starttls()
        if settings.mail_username:
            client.login(settings.mail_username, settings.mail_password or "")
        return client


mailer = Mailer()
