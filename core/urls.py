from django.urls import path
from . import views

urlpatterns = [
    # Shop selection
    path('', views.select_shop, name='select_shop'),

    # Auth
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('change-password/', views.change_password, name='change_password'),

    # Dashboard
    path('dashboard/', views.dashboard, name='dashboard'),

    # Products
    path('products/', views.product_list, name='product_list'),
    path('products/add/', views.product_add, name='product_add'),
    path('products/<int:pk>/edit/', views.product_edit, name='product_edit'),
    path('products/<int:pk>/delete/', views.product_delete, name='product_delete'),

    # AI Command
    path('ai/command/', views.ai_command, name='ai_command'),

    # POS / Billing
    path('pos/', views.pos_billing, name='pos_billing'),
    path('pos/checkout/', views.pos_checkout, name='pos_checkout'),
    path('invoice/<int:invoice_id>/print/', views.print_invoice, name='print_invoice'),

    # Reports
    path('reports/', views.reports, name='reports'),
    path('reports/download-excel/', views.download_excel, name='download_excel'),

    # API
    path('api/products/', views.api_products, name='api_products'),
    path('api/stats/', views.api_stats, name='api_stats'),
]
