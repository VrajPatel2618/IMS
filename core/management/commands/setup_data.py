"""
Management command: python manage.py setup_data
Creates shops, admin user, owners, staff, categories, and products.
"""

from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from core.models import Shop, UserProfile, Product, Category


class Command(BaseCommand):
    help = 'Setup initial data: shops, admin, owners, staff, categories, and sample products'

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

        # ── Categories ─────────────────────────────────
        cat_soap, _ = Category.objects.get_or_create(shop=rang, name='Soaps')
        cat_paste, _ = Category.objects.get_or_create(shop=rang, name='Toothpaste')
        cat_shampoo, _ = Category.objects.get_or_create(shop=rang, name='Shampoo')
        
        cat_grocery, _ = Category.objects.get_or_create(shop=unnati, name='Groceries')
        cat_detergent, _ = Category.objects.get_or_create(shop=unnati, name='Cleaning')

        # ── Admin (superuser — all shops) ─────────────
        self._create_superuser('Vraj', 'vrajp2800@gmail.com', 'vraj@2625')

        # ── Rang Sagar ────────────────────────────────
        self._create_user('Shailesh', 'vrajp2800@gmail.com', 'shailesh@2625', rang, 'owner')
        self._create_user('Deep', 'vrajp2800@gmail.com', 'deep@2625', rang, 'staff')

        # ── Unnati ────────────────────────────────────
        self._create_user('Rohit', 'vrajp2800@gmail.com', 'rohit@2625', unnati, 'owner')
        self._create_user('Chirag', 'vrajp2800@gmail.com', 'chirag@2625', unnati, 'staff')

        # ── Sample Products for Rang Sagar ────────────
        rang_products = [
            ('Lux Soap', 'HUL', 100, 18, 25, cat_soap),
            ('Dove Soap', 'HUL', 80, 35, 45, cat_soap),
            ('Colgate Paste', 'Colgate', 60, 45, 60, cat_paste),
            ('Sunsilk Shampoo', 'HUL', 40, 80, 110, cat_shampoo),
            ('Fair & Lovely', 'HUL', 5, 55, 75, cat_shampoo), # Low stock example
        ]
        for pname, comp, qty, buy, sell, cat in rang_products:
            p, created = Product.objects.get_or_create(
                shop=rang, product_name=pname,
                defaults={'company_name': comp, 'quantity': qty, 'buy_price': buy, 'sell_price': sell, 'category': cat}
            )
            if created:
                self.stdout.write(f'  📦 {pname} → {rang.name}')

        # ── Sample Products for Unnati ─────────────────
        unnati_products = [
            ('Tata Salt', 'Tata', 200, 18, 22, cat_grocery),
            ('Ariel Detergent', 'P&G', 50, 120, 155, cat_detergent),
            ('Maggi Noodles', 'Nestle', 150, 12, 15, cat_grocery),
            ('Amul Butter', 'Amul', 30, 50, 65, cat_grocery),
            ('Britannia Biscuits', 'Britannia', 100, 20, 25, cat_grocery),
        ]
        for pname, comp, qty, buy, sell, cat in unnati_products:
            p, created = Product.objects.get_or_create(
                shop=unnati, product_name=pname,
                defaults={'company_name': comp, 'quantity': qty, 'buy_price': buy, 'sell_price': sell, 'category': cat}
            )
            if created:
                self.stdout.write(f'  📦 {pname} → {unnati.name}')

        # ── Summary ───────────────────────────────────
        self.stdout.write('')
        self.stdout.write(self.style.SUCCESS('🎉 Setup complete!'))
        self.stdout.write('')
        self.stdout.write('╔══════════════════════════════════════════════════════╗')
        self.stdout.write('║            LOGIN CREDENTIALS                         ║')
        self.stdout.write('╠══════════════════════════════════════════════════════╣')
        self.stdout.write('║  👑 ADMIN                                            ║')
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

    def _create_superuser(self, username, email, password):
        if not User.objects.filter(username=username).exists():
            User.objects.create_superuser(username=username, email=email, password=password)
            self.stdout.write(self.style.SUCCESS(f'✅ Superuser: {username}'))
        else:
            u = User.objects.get(username=username)
            u.set_password(password)
            u.save()

    def _create_user(self, username, email, password, shop, role):
        if not User.objects.filter(username=username).exists():
            u = User.objects.create_user(username=username, email=email, password=password)
            UserProfile.objects.create(user=u, shop=shop, role=role)
            self.stdout.write(self.style.SUCCESS(f'✅ {role.upper()}: {username}'))
        else:
            u = User.objects.get(username=username)
            u.set_password(password)
            u.save()
            profile, _ = UserProfile.objects.get_or_create(user=u, defaults={'shop': shop, 'role': role})
            profile.shop = shop
            profile.role = role
            profile.save()
