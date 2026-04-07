from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone


class Shop(models.Model):
    SHOP_CHOICES = [
        ('rang_sagar', 'Rang Sagar'),
        ('unnati', 'Unnati'),
    ]
    name = models.CharField(max_length=100, unique=True)
    slug = models.CharField(max_length=50, unique=True, choices=SHOP_CHOICES)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = 'Shop'
        verbose_name_plural = 'Shops'


class UserProfile(models.Model):
    ROLE_CHOICES = [
        ('owner', 'Owner'),
        ('staff', 'Staff'),
    ]
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    shop = models.ForeignKey(Shop, on_delete=models.CASCADE, related_name='users')
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default='staff')

    def __str__(self):
        return f"{self.user.username} ({self.role}) - {self.shop.name}"

    @property
    def is_owner(self):
        return self.role == 'owner'

    @property
    def is_staff_role(self):
        return self.role == 'staff'

    class Meta:
        verbose_name = 'User Profile'
        verbose_name_plural = 'User Profiles'


class Product(models.Model):
    shop = models.ForeignKey(Shop, on_delete=models.CASCADE, related_name='products')
    product_name = models.CharField(max_length=200)
    company_name = models.CharField(max_length=200, blank=True, default='')
    quantity = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    buy_price = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    sell_price = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    last_updated = models.DateTimeField(auto_now=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.product_name} ({self.shop.name})"

    @property
    def stock_value(self):
        return self.quantity * self.buy_price

    @property
    def profit_per_unit(self):
        return self.sell_price - self.buy_price

    class Meta:
        verbose_name = 'Product'
        verbose_name_plural = 'Products'
        ordering = ['product_name']
        unique_together = ['shop', 'product_name']


class Transaction(models.Model):
    TYPE_CHOICES = [
        ('BUY', 'Buy'),
        ('SELL', 'Sell'),
    ]
    shop = models.ForeignKey(Shop, on_delete=models.CASCADE, related_name='transactions')
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='transactions')
    transaction_type = models.CharField(max_length=10, choices=TYPE_CHOICES)
    quantity = models.DecimalField(max_digits=10, decimal_places=2)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    date = models.DateTimeField(default=timezone.now)
    notes = models.TextField(blank=True, default='')
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)

    def __str__(self):
        return f"{self.transaction_type} - {self.product.product_name} x{self.quantity}"

    @property
    def total_amount(self):
        return self.quantity * self.price

    class Meta:
        verbose_name = 'Transaction'
        verbose_name_plural = 'Transactions'
        ordering = ['-date']


class AICommandLog(models.Model):
    shop = models.ForeignKey(Shop, on_delete=models.CASCADE, related_name='ai_logs')
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    command_text = models.TextField()
    parsed_intent = models.CharField(max_length=50, blank=True)
    response = models.TextField(blank=True)
    success = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"[{self.shop.name}] {self.command_text[:50]}"

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'AI Command Log'
        verbose_name_plural = 'AI Command Logs'
