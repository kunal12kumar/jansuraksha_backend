"""
Email service for sending OTP and notification emails
"""
import logging
from typing import Optional
from jinja2 import Template
from fastapi_mail import FastMail, MessageSchema, ConnectionConfig, MessageType
from app.config import settings

logger = logging.getLogger(__name__)

# Global email service instance
_email_service = None


class EmailService:
    """Email service using SMTP via fastapi-mail"""
    
    def __init__(self):
        self.fastmail = None
        self._initialize()
    
    def _initialize(self):
        """Initialize FastMail with SMTP configuration"""
        try:
            if not settings.SMTP_HOST or not settings.SMTP_USER or not settings.SMTP_PASSWORD:
                logger.warning("⚠️  SMTP credentials not fully configured. Email service disabled.")
                return
            
            # Use FROM_EMAIL if available, otherwise use SMTP_USER
            from_email = settings.FROM_EMAIL or settings.SMTP_FROM_EMAIL or settings.SMTP_USER
            from_name = settings.FROM_NAME or settings.APP_NAME
            
            conf = ConnectionConfig(
                MAIL_USERNAME=settings.SMTP_USER,
                MAIL_PASSWORD=settings.SMTP_PASSWORD,
                MAIL_FROM=from_email,
                MAIL_PORT=settings.SMTP_PORT,
                MAIL_SERVER=settings.SMTP_HOST,
                MAIL_FROM_NAME=from_name,
                MAIL_STARTTLS=True,
                MAIL_SSL_TLS=False,
                USE_CREDENTIALS=True,
                VALIDATE_CERTS=True
            )
            
            self.fastmail = FastMail(conf)
            logger.info("✅ Email service (SMTP) initialized successfully")
        
        except Exception as e:
            logger.error(f"❌ Failed to initialize email service: {e}")
            self.fastmail = None
    
    async def send_email(
        self,
        to_email: str,
        subject: str,
        html_content: str,
        text_content: Optional[str] = None
    ) -> dict:
        """Send email via SMTP"""
        if not self.fastmail:
            return {"success": False, "error": "Email service not initialized"}
        
        try:
            message = MessageSchema(
                subject=subject,
                recipients=[to_email],
                body=html_content,
                subtype=MessageType.html,
            )
            
            await self.fastmail.send_message(message)
            logger.info(f"✅ Email sent to {to_email}")
            
            return {
                "success": True,
                "to": to_email,
                "subject": subject,
            }
        
        except Exception as e:
            logger.error(f"❌ Failed to send email to {to_email}: {e}")
            return {"success": False, "error": str(e), "to": to_email}
    
    def generate_otp_email_html(
        self,
        user_name: str,
        otp_code: str
    ) -> str:
        """Generate HTML email template for OTP verification"""
        template_str = """
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <style>
                body { font-family: Arial, sans-serif; line-height: 1.6; color: #333; margin: 0; padding: 0; }
                .container { max-width: 600px; margin: 0 auto; padding: 20px; }
                .header { background: linear-gradient(135deg, #4f46e5 0%, #7c3aed 100%); color: white; padding: 30px; text-align: center; border-radius: 10px 10px 0 0; }
                .content { padding: 30px; background: #f9f9f9; }
                .otp-box { background: white; padding: 30px; border-radius: 8px; margin: 20px 0; box-shadow: 0 2px 4px rgba(0,0,0,0.1); text-align: center; }
                .otp-code { font-size: 36px; font-weight: bold; color: #4f46e5; letter-spacing: 10px; margin: 20px 0; font-family: 'Courier New', monospace; }
                .footer { text-align: center; padding: 20px; color: #666; font-size: 12px; background: #f0f0f0; border-radius: 0 0 10px 10px; }
                .warning { color: #d97706; font-size: 14px; margin-top: 15px; padding: 10px; background: #fef3c7; border-radius: 5px; }
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <h1>🔐 Verify Your Email</h1>
                </div>
                <div class="content">
                    <h2 style="color: #333; margin-top: 0;">Hello {{ user_name }}!</h2>
                    <p>Thank you for signing up for Jan Suraksha. Please verify your email address by entering the OTP code below:</p>
                    <div class="otp-box">
                        <p style="color: #666; margin-bottom: 10px;">Your verification code is:</p>
                        <div class="otp-code">{{ otp_code }}</div>
                        <p style="color: #666; margin-top: 10px;">This code will expire in {{ expiry_minutes }} minutes</p>
                    </div>
                    <div class="warning">
                        ⚠️ <strong>Security Notice:</strong> If you didn't request this code, please ignore this email and do not share this code with anyone.
                    </div>
                </div>
                <div class="footer">
                    <p>This is an automated email from {{ app_name }}</p>
                    <p><a href="{{ app_url }}" style="color: #4f46e5;">Visit Jan Suraksha</a></p>
                </div>
            </div>
        </body>
        </html>
        """
        
        template = Template(template_str)
        return template.render(
            user_name=user_name,
            otp_code=otp_code,
            expiry_minutes=settings.OTP_EXPIRE_MINUTES,
            app_name=settings.APP_NAME,
            app_url=settings.APP_URL
        )


def get_email_service() -> EmailService:
    """Get or create email service instance"""
    global _email_service
    if _email_service is None:
        _email_service = EmailService()
    return _email_service

