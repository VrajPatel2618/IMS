"""
Management command to configure the Google OAuth social application in Django.
Run this once after setting GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET in .env
"""
from django.core.management.base import BaseCommand
from django.contrib.sites.models import Site
from django.conf import settings


class Command(BaseCommand):
    help = 'Set up Google OAuth Social Application in Django'

    def handle(self, *args, **options):
        from allauth.socialaccount.models import SocialApp

        client_id = settings.SOCIALACCOUNT_PROVIDERS.get('google', {}).get('APP', {}).get('client_id', '')
        secret = settings.SOCIALACCOUNT_PROVIDERS.get('google', {}).get('APP', {}).get('secret', '')

        if not client_id or 'your-google' in client_id:
            self.stdout.write('ERROR: GOOGLE_CLIENT_ID not set in .env file')
            return

        site = Site.objects.get(id=settings.SITE_ID)

        app, created = SocialApp.objects.get_or_create(
            provider='google',
            defaults={
                'name': 'Google',
                'client_id': client_id,
                'secret': secret,
            }
        )

        if not created:
            app.client_id = client_id
            app.secret = secret
            app.save()

        app.sites.add(site)

        action = 'Created' if created else 'Updated'
        self.stdout.write(f'[OK] {action} Google Social App')
        self.stdout.write(f'     Client ID: {client_id[:30]}...')
        self.stdout.write(f'     Site: {site.domain}')
        self.stdout.write('\nGoogle OAuth is now configured! Test login at:')
        self.stdout.write('  http://127.0.0.1:8000/')
