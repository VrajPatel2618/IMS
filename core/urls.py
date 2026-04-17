from django.urls import path
from . import views

urlpatterns = [
    # Shop selection
    path('', views.select_shop, name='select_shop'),

    # Auth
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),

    # Dashboard
    path('dashboard/', views.dashboard, name='dashboard'),

    # Spreadsheet
    path('spreadsheet/', views.open_spreadsheet, name='open_spreadsheet'),

    # Products
    path('products/', views.product_list, name='product_list'),
    path('products/add/', views.product_add, name='product_add'),
    path('products/<int:pk>/edit/', views.product_edit, name='product_edit'),
    path('products/<int:pk>/delete/', views.product_delete, name='product_delete'),

    # Categories
    path('categories/', views.category_list, name='category_list'),

    # AI Command
    path('ai/command/', views.ai_command, name='ai_command'),

    # Reports
    path('reports/', views.reports, name='reports'),

    # API
    path('api/products/', views.api_products, name='api_products'),
    path('api/stats/', views.api_stats, name='api_stats'),
]
