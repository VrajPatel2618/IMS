"""
Custom allauth adapter - restricts login to whitelisted Google emails only.
Compatible with django-allauth v65+
"""
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter
from allauth.core.exceptions import ImmediateHttpResponse
from django.shortcuts import redirect
from django.contrib import messages
from django.conf import settings


class WhitelistSocialAccountAdapter(DefaultSocialAccountAdapter):
    """Only allow pre-approved Google emails to log in."""

    def pre_social_login(self, request, sociallogin):
        """Block any email not in the whitelist before account creation."""
        # Get email from Google's extra_data
        email = (
            sociallogin.account.extra_data.get('email', '')
            or sociallogin.email_addresses[0].email if sociallogin.email_addresses else ''
        ).lower()

        allowed = [e.lower() for e in settings.ALLOWED_GOOGLE_EMAILS]

        if email and email not in allowed:
            messages.error(
                request,
                f"Access denied. '{email}' is not authorized to use this system."
            )
            raise ImmediateHttpResponse(redirect('select_shop'))

    def is_open_for_signup(self, request, sociallogin):
        """
        Only allow signup if the email is whitelisted.
        Prevents any random Google account from creating a new user.
        """
        try:
            email = (
                sociallogin.account.extra_data.get('email', '')
            ).lower()
            allowed = [e.lower() for e in settings.ALLOWED_GOOGLE_EMAILS]
            return email in allowed
        except Exception:
            return False

    def save_user(self, request, sociallogin, form=None):
        """Save user and auto-assign shop profile."""
        user = super().save_user(request, sociallogin, form)
        self._assign_user_profile(user)
        return user

    def _assign_user_profile(self, user):
        """Auto-assign shop profile and permissions based on email."""
        from core.models import UserProfile, Shop

        email = user.email.lower()
        shop_map = {k.lower(): v for k, v in settings.GOOGLE_EMAIL_SHOP_MAP.items()}
        admin_email = settings.ALLOWED_GOOGLE_EMAILS[0].lower()

        # Don't create duplicate profile if already exists
        if UserProfile.objects.filter(user=user).exists():
            return

        if email == admin_email:
            # Grant admin full Django access
            user.is_staff = True
            user.is_superuser = True
            user.save(update_fields=['is_staff', 'is_superuser'])
            UserProfile.objects.get_or_create(
                user=user, defaults={'role': 'admin', 'shop': None}
            )
        elif email in shop_map:
            shop_slug = shop_map[email]
            shop = Shop.objects.filter(slug=shop_slug).first()
            UserProfile.objects.get_or_create(
                user=user, defaults={'role': shop_slug, 'shop': shop}
            )
