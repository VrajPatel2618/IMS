from django.contrib import admin
from .models import Shop, UserProfile, Product, Transaction, AICommandLog


@admin.register(Shop)
class ShopAdmin(admin.ModelAdmin):
    list_display = ['name', 'slug', 'created_at']
    prepopulated_fields = {'slug': ('name',)}


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ['user', 'shop']
    list_filter = ['shop']


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ['product_name', 'company_name', 'shop', 'quantity', 'buy_price', 'sell_price', 'last_updated']
    list_filter = ['shop', 'company_name']
    search_fields = ['product_name', 'company_name']


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = ['product', 'shop', 'transaction_type', 'quantity', 'price', 'date']
    list_filter = ['shop', 'transaction_type', 'date']
    search_fields = ['product__product_name']
    date_hierarchy = 'date'


@admin.register(AICommandLog)
class AICommandLogAdmin(admin.ModelAdmin):
    list_display = ['shop', 'user', 'command_text', 'parsed_intent', 'success', 'created_at']
    list_filter = ['shop', 'success', 'parsed_intent']
