import secrets

from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone

from store.models import EmailOTP

MAX_OTP_ATTEMPTS = 5
OTP_EXPIRY_MINUTES = 5


def issue_otp(email: str, purpose: str) -> str:
    """Create or refresh a 6-digit OTP and send it to the user's email."""
    normalized_email = email.strip().lower()
    code = f'{secrets.randbelow(900000) + 100000}'

    EmailOTP.objects.update_or_create(
        email=normalized_email,
        purpose=purpose,
        defaults={
            'otp': code,
            'attempts': 0,
            'is_used': False,
            'created_at': timezone.now(),
        },
    )

    subject = 'ShoeStore — Your Verification OTP' if purpose == EmailOTP.PURPOSE_SIGNUP else 'ShoeStore — Password Reset OTP'
    body = (
        f'Hello,\n\n'
        f'Your ShoeStore verification code is: {code}\n'
        f'This code expires in {OTP_EXPIRY_MINUTES} minutes.\n\n'
        f'If you did not request this, please ignore this email.'
    )

    send_mail(
        subject=subject,
        message=body,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[normalized_email],
        fail_silently=False,
    )
    return code


def verify_otp(email: str, purpose: str, code: str) -> tuple[bool, str]:
    """Validate OTP against expiry, attempt limit, and single-use flag."""
    normalized_email = email.strip().lower()
    otp_obj = EmailOTP.objects.filter(email=normalized_email, purpose=purpose, is_used=False).first()

    if not otp_obj:
        return False, 'No active OTP found. Please request a new code.'

    if otp_obj.is_expired(OTP_EXPIRY_MINUTES):
        otp_obj.is_used = True
        otp_obj.save(update_fields=['is_used'])
        return False, 'OTP has expired. Please click Resend OTP.'

    if otp_obj.attempts >= MAX_OTP_ATTEMPTS:
        return False, 'Too many incorrect attempts. Please request a new OTP.'

    if otp_obj.otp != code.strip():
        otp_obj.attempts += 1
        otp_obj.save(update_fields=['attempts'])
        remaining = max(0, MAX_OTP_ATTEMPTS - otp_obj.attempts)
        return False, f'Invalid OTP. {remaining} attempt(s) remaining.'

    otp_obj.is_used = True
    otp_obj.save(update_fields=['is_used'])
    return True, ''
