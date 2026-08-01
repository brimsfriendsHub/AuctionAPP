from __future__ import annotations

import logging
import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

logger = logging.getLogger("auction_api.email")


class EmailService:
    """Generic SMTP sender, configured entirely via environment variables so it
    works against any SMTP relay (SendGrid, Mailgun, Gmail, etc.) without code
    changes — swap the env vars, not the service."""

    def __init__(self) -> None:
        self.smtp_host = os.environ.get("SMTP_HOST", "")
        self.smtp_port = int(os.environ.get("SMTP_PORT", "587"))
        self.smtp_user = os.environ.get("SMTP_USER", "")
        self.smtp_password = os.environ.get("SMTP_PASSWORD", "")
        self.sender = os.environ.get("EMAIL_FROM", "dontreply@gmail.com")
        self.support_email = os.environ.get("SUPPORT_EMAIL", "yuvaitboss@gmail.com")
        self.frontend_base_url = os.environ.get("FRONTEND_BASE_URL", "http://localhost:4200")

    def send_email(
        self, recipient_email: str, subject: str, html_content: str, sender_email: str | None = None
    ) -> bool:
        if not self.smtp_host or not self.smtp_user or not self.smtp_password:
            logger.error(
                "Email not sent to %s — SMTP_HOST/SMTP_USER/SMTP_PASSWORD are not configured",
                recipient_email,
            )
            return False

        sender = sender_email or self.sender

        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = sender
        msg["To"] = recipient_email
        msg.attach(MIMEText(html_content, "html"))

        try:
            with smtplib.SMTP(self.smtp_host, self.smtp_port, timeout=10) as server:
                server.starttls()
                server.login(self.smtp_user, self.smtp_password)
                server.sendmail(sender, [recipient_email], msg.as_string())
            logger.info("Email sent to %s | Subject: %s | From: %s", recipient_email, subject, sender)
            return True
        except Exception:
            logger.exception("Failed to send email to %s", recipient_email)
            return False

    def send_team_invitation(
        self, recipient_email: str, tournament_name: str, join_code: str, sender_email: str | None = None
    ) -> bool:
        invite_url = f"{self.frontend_base_url}/join?code={join_code}"
        subject = tournament_name

        html_content = f"""
        <html>
        <body style="font-family: Arial, sans-serif; background-color: #0b0f19; color: #ffffff; padding: 30px;">
          <div style="max-width: 560px; margin: 0 auto; background: #151d30; border: 1px solid #2a3654; border-radius: 12px; padding: 24px;">
            <h2 style="color: #f59e0b; margin-top: 0;">You're invited for Auction {tournament_name}</h2>
            <p>You have been added as a team owner for the upcoming live auction. Use the join code below to claim your team.</p>

            <div style="background: #0b0f19; border: 1px dashed #3b82f6; border-radius: 8px; padding: 16px; text-align: center; margin: 20px 0;">
              <p style="margin: 0 0 8px; font-size: 13px; color: #94a3b8;">YOUR JOIN CODE:</p>
              <h1 style="margin: 0; color: #3b82f6; letter-spacing: 4px;">{join_code}</h1>
            </div>

            <p style="text-align: center; margin-top: 24px;">
              <a href="{invite_url}" style="background: #3b82f6; color: white; padding: 12px 24px; text-decoration: none; border-radius: 6px; font-weight: bold; display: inline-block;">
                Join Team &amp; Participate &rarr;
              </a>
            </p>

            <p style="font-size: 12px; color: #64748b; margin-top: 30px; text-align: center;">
              Direct Link: <a href="{invite_url}" style="color: #3b82f6;">{invite_url}</a>
            </p>

            <hr style="border: none; border-top: 1px solid #2a3654; margin: 24px 0;" />

            <p style="font-size: 12px; color: #94a3b8; text-align: center;">
              For queries reach out: <a href="mailto:{self.support_email}" style="color: #3b82f6;">{self.support_email}</a><br />
              Regards,<br />
              Auctioner
            </p>
          </div>
        </body>
        </html>
        """

        return self.send_email(recipient_email, subject, html_content, sender_email=sender_email)

    def send_password_reset_email(self, recipient_email: str, reset_link: str) -> bool:
        subject = "Reset your Auction Arena password"

        html_content = f"""
        <html>
        <body style="font-family: Arial, sans-serif; background-color: #0b0f19; color: #ffffff; padding: 30px;">
          <div style="max-width: 560px; margin: 0 auto; background: #151d30; border: 1px solid #2a3654; border-radius: 12px; padding: 24px;">
            <h2 style="color: #f59e0b; margin-top: 0;">Reset your password</h2>
            <p>We received a request to reset the password for this account. This link expires in 1 hour.</p>

            <p style="text-align: center; margin-top: 24px;">
              <a href="{reset_link}" style="background: #3b82f6; color: white; padding: 12px 24px; text-decoration: none; border-radius: 6px; font-weight: bold; display: inline-block;">
                Reset Password &rarr;
              </a>
            </p>

            <p style="font-size: 12px; color: #64748b; margin-top: 30px; text-align: center;">
              Direct Link: <a href="{reset_link}" style="color: #3b82f6;">{reset_link}</a>
            </p>

            <p style="font-size: 12px; color: #94a3b8; text-align: center; margin-top: 16px;">
              If you didn't request this, you can safely ignore this email.
            </p>

            <hr style="border: none; border-top: 1px solid #2a3654; margin: 24px 0;" />

            <p style="font-size: 12px; color: #94a3b8; text-align: center;">
              For queries reach out: <a href="mailto:{self.support_email}" style="color: #3b82f6;">{self.support_email}</a><br />
              Regards,<br />
              Auctioner
            </p>
          </div>
        </body>
        </html>
        """

        return self.send_email(recipient_email, subject, html_content)


email_service = EmailService()
