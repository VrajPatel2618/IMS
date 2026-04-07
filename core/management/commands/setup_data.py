"""
Management command: python manage.py setup_data
Creates shops, admin user, owners, and staff.
"""

from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from core.models import Shop, UserProfile, Product, Category


class Command(BaseCommand):
    help = 'Setup initial data: shops, admin, owners, staff, and sample products'

    def handle(self, *args, **options):
        # ── Create Shops ──────────────────────────────
        rang, created = Shop.objects.get_or_create(
            slug='rang_sagar',
            defaults={'name': 'Rang Sagar'}
        )
        self.stdout.write(self.style.SUCCESS(f'✅ Shop: {rang.name}') if created else f'ℹ️  Shop: {rang.name}')

        unnati, created = Shop.objects.get_or_create(
            slug='unnati',
            defaults={'name': 'Unnati'}
        )
        self.stdout.write(self.style.SUCCESS(f'✅ Shop: {unnati.name}') if created else f'ℹ️  Shop: {unnati.name}')

        # ── Admin (superuser — all shops) ─────────────
        self._create_superuser('Vraj', 'vrajp2800@gmail.com', 'vraj@2625')

        # ── Rang Sagar — Owner ────────────────────────
        self._create_user('Shailesh', 'vrajp2800@gmail.com', 'shailesh@2625', rang, 'owner')

        # ── Rang Sagar — Staff ────────────────────────
        self._create_user('Deep', 'vrajp2800@gmail.com', 'deep@2625', rang, 'staff')

        # ── Unnati — Owner ────────────────────────────
        self._create_user('Rohit', 'vrajp2800@gmail.com', 'rohit@2625', unnati, 'owner')

        # ── Unnati — Staff ────────────────────────────
        self._create_user('Rohan', 'vrajp2800@gmail.com', 'rohan@2625', unnati, 'staff')

        # ── Categories & Products for Rang Sagar (Paint) ────────────
        rang_cats = {}
        for c in ['Interior Paint', 'Exterior Paint', 'Primer', 'Tools', 'Thinner']:
            cat, _ = Category.objects.get_or_create(shop=rang, name=c)
            rang_cats[c] = cat

        rang_products = [
            ('Asian Paints Royale (1L)', 'Asian Paints', 100, 450, 500, rang_cats['Interior Paint']),
            ('Nerolac Excel (4L)', 'Nerolac', 50, 1200, 1350, rang_cats['Exterior Paint']),
            ('Berger Primer (1L)', 'Berger', 60, 200, 240, rang_cats['Primer']),
            ('Paint Brush (4 inch)', 'Generic', 150, 40, 60, rang_cats['Tools']),
            ('NC Thinner (500ml)', 'Generic', 200, 50, 80, rang_cats['Thinner']),
        ]
        for pname, comp, qty, buy, sell, cat in rang_products:
            p, created = Product.objects.get_or_create(
                shop=rang, product_name=pname,
                defaults={'category': cat, 'company_name': comp, 'quantity': qty, 'buy_price': buy, 'sell_price': sell}
            )
            if created:
                self.stdout.write(f'  🎨 {pname} → {rang.name}')

        # ── Categories & Products for Unnati (Hardware) ─────────────────
        unnati_cats = {}
        for c in ['Building Materials', 'Plumbing', 'Electrical', 'Fasteners', 'Tools']:
            cat, _ = Category.objects.get_or_create(shop=unnati, name=c)
            unnati_cats[c] = cat

        unnati_products = [
            ('Portland Cement (50kg)', 'Ambuja', 200, 320, 380, unnati_cats['Building Materials']),
            ('PVC Pipe 1" (3m)', 'Astral', 150, 120, 160, unnati_cats['Plumbing']),
            ('Copper Wire 1.5sqmm (90m)', 'Polycab', 50, 900, 1100, unnati_cats['Electrical']),
            ('Steel Screws 2" (Box)', 'Generic', 300, 40, 65, unnati_cats['Fasteners']),
            ('Claw Hammer', 'Taparia', 80, 150, 220, unnati_cats['Tools']),
        ]
        for pname, comp, qty, buy, sell, cat in unnati_products:
            p, created = Product.objects.get_or_create(
                shop=unnati, product_name=pname,
                defaults={'category': cat, 'company_name': comp, 'quantity': qty, 'buy_price': buy, 'sell_price': sell}
            )
            if created:
                self.stdout.write(f'  🔩 {pname} → {unnati.name}')

        # ── Summary ───────────────────────────────────
        self.stdout.write('')
        self.stdout.write(self.style.SUCCESS('🎉 Setup complete!'))
        self.stdout.write('')
        self.stdout.write('╔══════════════════════════════════════════════════════╗')
        self.stdout.write('║            LOGIN CREDENTIALS                         ║')
        self.stdout.write('╠══════════════════════════════════════════════════════╣')
        self.stdout.write('║  👑 ADMIN (all shops)                                ║')
        self.stdout.write('║     Username : Vraj                                  ║')
        self.stdout.write('║     Password : vraj@2625                             ║')
        self.stdout.write('║                                                      ║')
        self.stdout.write('║  🎨 RANG SAGAR — Owner                               ║')
        self.stdout.write('║     Username : Shailesh                              ║')
        self.stdout.write('║     Password : shailesh@2625                         ║')
        self.stdout.write('║                                                      ║')
        self.stdout.write('║  🎨 RANG SAGAR — Staff                               ║')
        self.stdout.write('║     Username : Deep                                  ║')
        self.stdout.write('║     Password : deep@2625                             ║')
        self.stdout.write('║                                                      ║')
        self.stdout.write('║  🌿 UNNATI — Owner                                   ║')
        self.stdout.write('║     Username : Rohit                                 ║')
        self.stdout.write('║     Password : rohit@2625                            ║')
        self.stdout.write('║                                                      ║')
        self.stdout.write('║  🌿 UNNATI — Staff                                   ║')
        self.stdout.write('║     Username : Chirag                                ║')
        self.stdout.write('║     Password : chirag@2625                           ║')
        self.stdout.write('╚══════════════════════════════════════════════════════╝')
        self.stdout.write('')
        self.stdout.write('Run: python manage.py runserver')
        self.stdout.write('URL: http://127.0.0.1:8000/')

    def _create_superuser(self, username, email, password):
        if not User.objects.filter(username=username).exists():
            User.objects.create_superuser(username=username, email=email, password=password)
            self.stdout.write(self.style.SUCCESS(f'✅ Superuser: {username} / {password}'))
        else:
            # Update password every time so code is source of truth
            u = User.objects.get(username=username)
            u.set_password(password)
            u.save()
            self.stdout.write(f'🔑 Updated password: {username}')

    def _create_user(self, username, email, password, shop, role):
        if not User.objects.filter(username=username).exists():
            u = User.objects.create_user(username=username, email=email, password=password)
            UserProfile.objects.create(user=u, shop=shop, role=role)
            self.stdout.write(self.style.SUCCESS(f'✅ {role.upper()}: {username} / {password} → {shop.name}'))
        else:
            # Update password and role
            u = User.objects.get(username=username)
            u.set_password(password)
            u.save()
            profile, _ = UserProfile.objects.get_or_create(user=u, defaults={'shop': shop, 'role': role})
            profile.shop = shop
            profile.role = role
            profile.save()
            self.stdout.write(f'🔑 Updated: {username} ({role}) → {shop.name}')
