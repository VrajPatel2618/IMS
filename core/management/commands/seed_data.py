from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from django.contrib.sites.models import Site
from django.conf import settings


class Command(BaseCommand):
    help = 'Seed initial shops, users, and categories'

    def handle(self, *args, **options):
        self.stdout.write('Seeding initial data...\n')

        # Fix Django sites
        site, _ = Site.objects.update_or_create(
            id=settings.SITE_ID,
            defaults={'domain': 'localhost:8000', 'name': 'Padmani Stores'}
        )
        self.stdout.write(f'  [OK] Site: {site.domain}')

        from core.models import Shop, UserProfile, Category

        # Create shops
        rang_sagar, _ = Shop.objects.get_or_create(slug='rang_sagar', defaults={'name': 'Rang Sagar'})
        unnati, _ = Shop.objects.get_or_create(slug='unnati', defaults={'name': 'Unnati'})
        self.stdout.write('  [OK] Shops: Rang Sagar, Unnati')

        # Default categories
        for cat_name in ['Asian Paints', 'Berger Paints', 'Nerolac', 'Indigo', 'Kansai Paints',
                         'Distemper', 'Primer', 'Putty', 'Thinner', 'Enamel', 'Acrylic', 'Accessories']:
            Category.objects.get_or_create(shop=rang_sagar, name=cat_name)

        for cat_name in ['Pipes and Fittings', 'Nuts and Bolts', 'Locks and Hinges', 'Electrical',
                         'Plumbing', 'Hand Tools', 'Power Tools', 'Adhesives', 'Safety Equipment',
                         'GI Fittings', 'CPVC Fittings', 'PVC Fittings']:
            Category.objects.get_or_create(shop=unnati, name=cat_name)
        self.stdout.write('  [OK] Categories seeded')

        # Admin user
        admin_email = settings.ALLOWED_GOOGLE_EMAILS[0]
        admin_user, created = User.objects.get_or_create(
            email=admin_email,
            defaults={'username': 'admin', 'is_staff': True, 'is_superuser': True, 'first_name': 'Admin'}
        )
        if created:
            admin_user.set_password('admin_temp_2024!')
            admin_user.save()
        UserProfile.objects.get_or_create(user=admin_user, defaults={'role': 'admin', 'shop': None})
        self.stdout.write(f'  [OK] Admin: {admin_email}')

        # Rang Sagar user
        rs_email = settings.ALLOWED_GOOGLE_EMAILS[1]
        rs_user, created = User.objects.get_or_create(
            email=rs_email, defaults={'username': 'rang_sagar_user', 'first_name': 'Rang Sagar'}
        )
        if created:
            rs_user.set_password('rangsagar_temp_2024!')
            rs_user.save()
        UserProfile.objects.get_or_create(user=rs_user, defaults={'role': 'rang_sagar', 'shop': rang_sagar})
        self.stdout.write(f'  [OK] Rang Sagar user: {rs_email}')

        # Unnati user
        un_email = settings.ALLOWED_GOOGLE_EMAILS[2]
        un_user, created = User.objects.get_or_create(
            email=un_email, defaults={'username': 'unnati_user', 'first_name': 'Unnati'}
        )
        if created:
            un_user.set_password('unnati_temp_2024!')
            un_user.save()
        UserProfile.objects.get_or_create(user=un_user, defaults={'role': 'unnati', 'shop': unnati})
        self.stdout.write(f'  [OK] Unnati user: {un_email}')

        self.stdout.write('\nSeeding complete!\n')
        self.stdout.write('Admin login (dev): username=admin  password=admin_temp_2024!\n')
        self.stdout.write('Real login: use Google Sign-In at /accounts/google/login/\n')
