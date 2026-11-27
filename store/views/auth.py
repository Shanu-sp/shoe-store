from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from store.forms import (
    ForgotPasswordForm,
    LoginForm,
    OTPVerifyForm,
    ResetPasswordForm,
    SignupForm,
)
from store.models import EmailOTP
from store.services.otp import issue_otp, verify_otp


def signup(request):
    if request.user.is_authenticated:
        return redirect('store:home')

    form = SignupForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        username = form.cleaned_data['username']
        email = form.cleaned_data['email']
        password = form.cleaned_data['password']

        # Reuse unverified inactive account for same email if signup was restarted
        existing_inactive = User.objects.filter(email__iexact=email, is_active=False).first()
        if existing_inactive:
            existing_inactive.username = username
            existing_inactive.set_password(password)
            existing_inactive.save()
        else:
            user = User.objects.create_user(
                username=username,
                email=email,
                password=password,
                is_active=False,
            )
            user.save()

        try:
            issue_otp(email, EmailOTP.PURPOSE_SIGNUP)
        except Exception:
            messages.error(request, 'Could not send OTP email right now. Please try again.')
            return render(request, 'store/account/signup.html', {'form': form})

        request.session['otp_email'] = email
        request.session['otp_purpose'] = EmailOTP.PURPOSE_SIGNUP
        messages.info(request, f'A 6-digit verification code was sent to {email}.')
        return redirect('store:verify_signup_otp')

    return render(request, 'store/account/signup.html', {'form': form})


def verify_signup_otp(request):
    email = request.session.get('otp_email')
    purpose = request.session.get('otp_purpose')
    if not email or purpose != EmailOTP.PURPOSE_SIGNUP:
        messages.error(request, 'Verification session expired. Please sign up again.')
        return redirect('store:signup')

    form = OTPVerifyForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        ok, err = verify_otp(email, EmailOTP.PURPOSE_SIGNUP, form.cleaned_data['otp'])
        if ok:
            user = User.objects.filter(email__iexact=email).first()
            if not user:
                messages.error(request, 'Account not found. Please sign up again.')
                return redirect('store:signup')
            user.is_active = True
            user.save(update_fields=['is_active'])
            request.session.pop('otp_email', None)
            request.session.pop('otp_purpose', None)
            messages.success(request, 'Email verified! Your account is active—please log in.')
            return redirect('store:login')
        messages.error(request, err)

    return render(
        request,
        'store/account/verify_otp.html',
        {
            'form': form,
            'email': email,
            'heading': 'Verify Your Email',
            'subtitle': f'Enter the 6-digit code sent to {email}',
        },
    )


def login_request(request):
    if request.user.is_authenticated:
        return redirect('store:home')

    next_url = request.GET.get('next') or request.POST.get('next') or ''
    form = LoginForm(request.POST or None)

    if request.method == 'POST' and form.is_valid():
        identifier = form.cleaned_data['username'].strip()
        password = form.cleaned_data['password']

        username = identifier
        if '@' in identifier:
            matched_user = User.objects.filter(email__iexact=identifier).first()
            if matched_user:
                username = matched_user.username

        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            messages.success(request, f'Welcome back, {user.username}!')
            if next_url and url_has_allowed_host_and_scheme(
                next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
            ):
                return redirect(next_url)
            return redirect('store:home')

        pending_user = User.objects.filter(username__iexact=username, is_active=False).first()
        if pending_user and pending_user.check_password(password):
            request.session['otp_email'] = pending_user.email
            request.session['otp_purpose'] = EmailOTP.PURPOSE_SIGNUP
            try:
                issue_otp(pending_user.email, EmailOTP.PURPOSE_SIGNUP)
            except Exception:
                pass
            messages.warning(request, 'Please verify your email OTP before logging in.')
            return redirect('store:verify_signup_otp')

        messages.error(request, 'Invalid username/email or password.')

    return render(request, 'store/account/login.html', {'form': form, 'next': next_url})


@require_POST
def logout_view(request):
    logout(request)
    messages.info(request, 'You have been logged out.')
    return redirect('store:home')


def forgot_password(request):
    form = ForgotPasswordForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        email = form.cleaned_data['email'].strip().lower()
        user = User.objects.filter(email__iexact=email, is_active=True).first()
        if not user:
            messages.error(request, 'No active account found with that email address.')
            return render(request, 'store/account/forgot_password.html', {'form': form})

        try:
            issue_otp(email, EmailOTP.PURPOSE_RESET)
        except Exception:
            messages.error(request, 'Unable to send reset OTP email. Please try again.')
            return render(request, 'store/account/forgot_password.html', {'form': form})

        request.session['otp_email'] = email
        request.session['otp_purpose'] = EmailOTP.PURPOSE_RESET
        request.session.pop('reset_verified_email', None)
        messages.info(request, f'Password reset OTP sent to {email}.')
        return redirect('store:verify_forgot_otp')

    return render(request, 'store/account/forgot_password.html', {'form': form})


def verify_forgot_otp(request):
    email = request.session.get('otp_email')
    purpose = request.session.get('otp_purpose')
    if not email or purpose != EmailOTP.PURPOSE_RESET:
        messages.error(request, 'Session expired. Please request a password reset again.')
        return redirect('store:forgot_password')

    form = OTPVerifyForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        ok, err = verify_otp(email, EmailOTP.PURPOSE_RESET, form.cleaned_data['otp'])
        if ok:
            request.session['reset_verified_email'] = email
            request.session.pop('otp_email', None)
            request.session.pop('otp_purpose', None)
            return redirect('store:reset_password')
        messages.error(request, err)

    return render(
        request,
        'store/account/verify_otp.html',
        {
            'form': form,
            'email': email,
            'heading': 'Verify Reset OTP',
            'subtitle': f'Enter the 6-digit reset code sent to {email}',
        },
    )


def reset_password(request):
    email = request.session.get('reset_verified_email')
    if not email:
        messages.error(request, 'Session expired. Please verify your email first.')
        return redirect('store:forgot_password')

    form = ResetPasswordForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = User.objects.filter(email__iexact=email, is_active=True).first()
        if not user:
            messages.error(request, 'Account not found.')
            return redirect('store:forgot_password')

        user.set_password(form.cleaned_data['password'])
        user.save()
        request.session.pop('reset_verified_email', None)
        messages.success(request, 'Password updated successfully. Please log in.')
        return redirect('store:login')

    return render(request, 'store/account/reset_password.html', {'form': form})


@require_POST
def resend_otp(request):
    email = request.session.get('otp_email')
    purpose = request.session.get('otp_purpose')
    if not email or not purpose:
        messages.error(request, 'OTP session expired. Please start again.')
        return redirect('store:login')

    try:
        issue_otp(email, purpose)
        messages.success(request, f'A fresh OTP has been sent to {email}.')
    except Exception:
        messages.error(request, 'Could not resend OTP email right now.')

    if purpose == EmailOTP.PURPOSE_RESET:
        return redirect('store:verify_forgot_otp')
    return redirect('store:verify_signup_otp')
