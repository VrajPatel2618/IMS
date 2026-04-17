import json
from decimal import Decimal
from datetime import date, datetime

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse, HttpResponseRedirect
from django.views.decorators.http import require_POST
from django.utils import timezone
from django.db.models import Sum
from django.conf import settings

from .models import Shop, UserProfile, Product, Transaction, AICommandLog, Category
from .ai_parser import parse_command, generate_report_response
from .sheets_handler import sync_products_to_sheet, append_transaction_to_sheet


# ─── Helpers ────────────────────────────────────────────────────────────────

def get_selected_shop(request):
    """Get currently selected Shop object from session."""
    shop_slug = request.session.get('selected_shop')
    if not shop_slug:
        return None
    return Shop.objects.filter(slug=shop_slug).first()


def get_user_role(request):
    """Return 'admin', 'rang_sagar', or 'unnati' for the current user."""
    if request.user.is_superuser:
        return 'admin'
    try:
        return request.user.profile.role
    except Exception:
        return None


def can_access_shop(request, shop):
    """Check if current user can access the given shop."""
    if request.user.is_superuser:
        return True
    try:
        profile = request.user.profile
        if profile.role == 'admin':
            return True
        return profile.shop == shop
    except Exception:
        return False


def shop_required(view_func):
    """Decorator: redirect to shop selection if no shop in session."""
    def wrapper(request, *args, **kwargs):
        if not request.session.get('selected_shop'):
            return redirect('select_shop')
        return view_func(request, *args, **kwargs)
    wrapper.__name__ = view_func.__name__
    return wrapper


def shop_access_required(view_func):
    """Decorator: block user from accessing a shop they don't belong to."""
    def wrapper(request, *args, **kwargs):
        shop = get_selected_shop(request)
        if shop and not can_access_shop(request, shop):
            messages.error(request, f'⛔ You are not authorized to access {shop.name}.')
            return redirect('select_shop')
        return view_func(request, *args, **kwargs)
    wrapper.__name__ = view_func.__name__
    return wrapper


# ─── Shop Selection ──────────────────────────────────────────────────────────

def select_shop(request):
    """Shop selection page — shows available shops based on user role."""
    # Not logged in → show all shops, redirect to login after selection
    if not request.user.is_authenticated:
        shops = Shop.objects.all()
        if request.method == 'POST':
            shop_slug = request.POST.get('shop')
            shop = Shop.objects.filter(slug=shop_slug).first()
            if shop:
                request.session['selected_shop'] = shop_slug
                return redirect('login')
            messages.error(request, 'Invalid shop selected.')
        return render(request, 'core/select_shop.html', {'shops': shops})

    # Logged-in user — filter shops by role
    role = get_user_role(request)
    if role == 'admin' or request.user.is_superuser:
        shops = Shop.objects.all()
    else:
        try:
            user_shop = request.user.profile.shop
            shops = Shop.objects.filter(id=user_shop.id) if user_shop else Shop.objects.none()
        except Exception:
            shops = Shop.objects.none()

    # POST: user picked a shop
    if request.method == 'POST':
        shop_slug = request.POST.get('shop')
        shop = Shop.objects.filter(slug=shop_slug).first()
        if shop and can_access_shop(request, shop):
            request.session['selected_shop'] = shop_slug
            return redirect('dashboard')
        messages.error(request, 'Access denied to that shop.')
        return redirect('select_shop')

    # Non-admin with only 1 shop → auto-select, skip the screen
    if shops.count() == 1 and role != 'admin':
        shop = shops.first()
        request.session['selected_shop'] = shop.slug
        return redirect('dashboard')

    return render(request, 'core/select_shop.html', {
        'shops': shops,
        'current_shop': request.session.get('selected_shop'),
    })



# ─── Login / Logout ──────────────────────────────────────────────────────────

def login_view(request):
    """Login page — shows Google sign-in for the selected shop."""
    # If already authenticated, go to select shop or dashboard
    if request.user.is_authenticated:
        if request.session.get('selected_shop'):
            return redirect('dashboard')
        return redirect('select_shop')

    # Must have selected a shop first
    shop_slug = request.session.get('selected_shop')
    if not shop_slug:
        return redirect('select_shop')

    shop = Shop.objects.filter(slug=shop_slug).first()
    return render(request, 'core/login.html', {'shop': shop})


@login_required
def logout_view(request):
    logout(request)
    request.session.flush()
    return redirect('login')


# ─── Dashboard ───────────────────────────────────────────────────────────────

@login_required
@shop_required
@shop_access_required
def dashboard(request):
    """Main dashboard view."""
    shop = get_selected_shop(request)

    products = Product.objects.filter(shop=shop).order_by('product_name')
    today = timezone.now().date()

    # Stats
    today_transactions = Transaction.objects.filter(shop=shop, date__date=today)
    today_buys = today_transactions.filter(transaction_type='BUY')
    today_sells = today_transactions.filter(transaction_type='SELL')

    today_stock_in = float(today_buys.aggregate(total=Sum('quantity'))['total'] or 0)
    today_stock_out = float(today_sells.aggregate(total=Sum('quantity'))['total'] or 0)
    today_count = today_transactions.count()

    # Total stock value (Qty × Buy Price)
    total_stock_value = sum(float(p.stock_value) for p in products)

    # Low stock (≤ 5)
    low_stock = products.filter(quantity__lte=5)

    # Recent transactions
    recent_transactions = Transaction.objects.filter(shop=shop).select_related('product')[:10]

    # Last 5 AI logs
    ai_logs = AICommandLog.objects.filter(shop=shop)[:5]

    return render(request, 'core/dashboard.html', {
        'shop': shop,
        'total_stock_value': total_stock_value,
        'total_products': products.count(),
        'today_stock_in': today_stock_in,
        'today_stock_out': today_stock_out,
        'today_count': today_count,
        'recent_transactions': recent_transactions,
        'low_stock': low_stock,
        'ai_logs': ai_logs,
        'user_role': get_user_role(request),
        'today': today,
    })


# ─── Open Spreadsheet ────────────────────────────────────────────────────────

@login_required
@shop_required
@shop_access_required
def open_spreadsheet(request):
    """Open the Google Sheet for the current shop in a new tab."""
    shop = get_selected_shop(request)
    sheet_id = ''
    if shop.slug == 'rang_sagar':
        sheet_id = settings.GOOGLE_SHEET_ID_RANG_SAGAR
    elif shop.slug == 'unnati':
        sheet_id = settings.GOOGLE_SHEET_ID_UNNATI

    if sheet_id:
        url = f'https://docs.google.com/spreadsheets/d/{sheet_id}'
        return HttpResponseRedirect(url)
    else:
        messages.warning(request, 'Google Sheet not configured yet. Please contact admin.')
        return redirect('dashboard')


# ─── Product CRUD ────────────────────────────────────────────────────────────

@login_required
@shop_required
@shop_access_required
def product_list(request):
    shop = get_selected_shop(request)
    products = Product.objects.filter(shop=shop).select_related('category').order_by('product_name')
    total_stock_value = sum(float(p.stock_value) for p in products)
    return render(request, 'core/product_list.html', {
        'shop': shop,
        'products': products,
        'total_stock_value': total_stock_value,
        'user_role': get_user_role(request),
    })


@login_required
@shop_required
@shop_access_required
def product_add(request):
    shop = get_selected_shop(request)
    categories = Category.objects.filter(shop=shop)

    if request.method == 'POST':
        product_name = request.POST.get('product_name', '').strip()
        company_name = request.POST.get('company_name', '').strip()
        quantity = request.POST.get('quantity', 0)
        unit = request.POST.get('unit', 'pcs').strip()
        buy_price = request.POST.get('buy_price', 0)
        sell_price = request.POST.get('sell_price', 0)
        category_id = request.POST.get('category')

        if not product_name:
            messages.error(request, 'Product name is required.')
        else:
            category = Category.objects.filter(id=category_id, shop=shop).first() if category_id else None
            product, created = Product.objects.get_or_create(
                shop=shop, product_name=product_name,
                defaults={
                    'company_name': company_name,
                    'quantity': quantity,
                    'unit': unit,
                    'buy_price': buy_price,
                    'sell_price': sell_price,
                    'category': category,
                }
            )
            if not created:
                product.company_name = company_name
                product.quantity = quantity
                product.unit = unit
                product.buy_price = buy_price
                product.sell_price = sell_price
                product.category = category
                product.save()
                messages.success(request, f'Product "{product_name}" updated.')
            else:
                messages.success(request, f'Product "{product_name}" added.')

            sync_products_to_sheet(shop)
            return redirect('product_list')

    return render(request, 'core/product_form.html', {'shop': shop, 'product': None, 'categories': categories})


@login_required
@shop_required
@shop_access_required
def product_edit(request, pk):
    shop = get_selected_shop(request)
    product = get_object_or_404(Product, pk=pk, shop=shop)
    categories = Category.objects.filter(shop=shop)

    if request.method == 'POST':
        product.product_name = request.POST.get('product_name', product.product_name).strip()
        product.company_name = request.POST.get('company_name', product.company_name).strip()
        product.quantity = request.POST.get('quantity', product.quantity)
        product.unit = request.POST.get('unit', product.unit).strip()
        product.buy_price = request.POST.get('buy_price', product.buy_price)
        product.sell_price = request.POST.get('sell_price', product.sell_price)
        category_id = request.POST.get('category')
        product.category = Category.objects.filter(id=category_id, shop=shop).first() if category_id else None
        product.save()
        sync_products_to_sheet(shop)
        messages.success(request, f'Product "{product.product_name}" updated.')
        return redirect('product_list')

    return render(request, 'core/product_form.html', {'shop': shop, 'product': product, 'categories': categories})


@login_required
@shop_required
@shop_access_required
def product_delete(request, pk):
    shop = get_selected_shop(request)
    product = get_object_or_404(Product, pk=pk, shop=shop)
    if request.method == 'POST':
        name = product.product_name
        product.delete()
        sync_products_to_sheet(shop)
        messages.success(request, f'Product "{name}" deleted.')
    return redirect('product_list')


# ─── AI Command (Press Enter) ────────────────────────────────────────────────

@login_required
@shop_required
@require_POST
def ai_command(request):
    """Process AI natural language stock command."""
    shop = get_selected_shop(request)

    try:
        data = json.loads(request.body)
        command_text = data.get('command', '').strip()
    except (json.JSONDecodeError, AttributeError):
        command_text = request.POST.get('command', '').strip()

    if not command_text:
        return JsonResponse({'success': False, 'error': 'Empty command.'})

    parsed = parse_command(command_text)
    intent = parsed['intent']
    log = AICommandLog(shop=shop, user=request.user, command_text=command_text, parsed_intent=intent)

    response_text = ''
    success = False

    try:
        if intent == 'BUY':
            result = _handle_buy(shop, parsed, request.user)
            response_text = result['message']
            success = result['success']

        elif intent == 'SELL':
            result = _handle_sell(shop, parsed, request.user)
            response_text = result['message']
            success = result['success']

        elif intent == 'REPORT':
            products = Product.objects.filter(shop=shop)
            today_txns = Transaction.objects.filter(shop=shop, date__date=timezone.now().date())
            response_text = generate_report_response(products, today_txns)
            success = True

        elif intent == 'QUERY':
            product_name = parsed.get('product_name', '')
            if product_name:
                products = Product.objects.filter(shop=shop, product_name__icontains=product_name)
                if products.exists():
                    lines = []
                    for p in products:
                        lines.append(
                            f'📦 {p.product_name}: {p.quantity} {p.unit} in stock '
                            f'(Buy: ₹{p.buy_price}, Sell: ₹{p.sell_price})'
                        )
                    response_text = '\n'.join(lines)
                else:
                    response_text = f'❌ Product "{product_name}" not found.'
            else:
                total = Product.objects.filter(shop=shop).count()
                total_value = sum(float(p.stock_value) for p in Product.objects.filter(shop=shop))
                response_text = f'📦 {shop.name} has {total} product(s). Total stock value: ₹{total_value:,.2f}'
            success = True

        else:
            response_text = parsed.get('error') or '❓ Command not understood. Try: "add 10 distemper bucket" or "sold 5 asian paint"'

    except Exception as e:
        response_text = f'Error processing command: {str(e)}'
        success = False

    log.response = response_text
    log.success = success
    log.save()

    return JsonResponse({
        'success': success,
        'intent': intent,
        'message': response_text,
        'parsed': {
            'product': parsed.get('product_name'),
            'quantity': parsed.get('quantity'),
            'price': parsed.get('price'),
        }
    })


def _handle_buy(shop, parsed, user):
    """Handle BUY intent — add stock."""
    if parsed.get('error') and not parsed.get('product_name'):
        return {'success': False, 'message': parsed['error']}

    product_name = parsed.get('product_name', '')
    quantity = parsed.get('quantity')
    price = parsed.get('price')

    if not product_name:
        return {'success': False, 'message': 'Product name not found in command.'}
    if quantity is None:
        return {'success': False, 'message': 'Quantity not specified.'}

    product = Product.objects.filter(shop=shop, product_name__iexact=product_name).first()
    if not product:
        product = Product.objects.create(
            shop=shop,
            product_name=product_name.title(),
            quantity=Decimal('0'),
            buy_price=Decimal(str(price)) if price is not None else Decimal('0'),
            sell_price=Decimal('0'),
        )

    if price is not None:
        product.buy_price = Decimal(str(price))
    product.quantity += Decimal(str(quantity))
    product.save()

    txn = Transaction.objects.create(
        shop=shop, product=product, transaction_type='BUY',
        quantity=Decimal(str(quantity)),
        price=Decimal(str(price)) if price is not None else product.buy_price,
        created_by=user
    )

    sync_products_to_sheet(shop)
    append_transaction_to_sheet(shop, txn)

    return {
        'success': True,
        'message': f'✅ Added {quantity} {product.unit} of {product.product_name}. New stock: {product.quantity} {product.unit}.'
    }


def _handle_sell(shop, parsed, user):
    """Handle SELL intent — reduce stock."""
    if parsed.get('error') and not parsed.get('product_name'):
        return {'success': False, 'message': parsed['error']}

    product_name = parsed.get('product_name', '')
    quantity = parsed.get('quantity')
    price = parsed.get('price')

    if not product_name:
        return {'success': False, 'message': 'Product name not found in command.'}
    if quantity is None:
        return {'success': False, 'message': 'Quantity not specified.'}

    product = Product.objects.filter(shop=shop, product_name__iexact=product_name).first()
    if not product:
        products = Product.objects.filter(shop=shop, product_name__icontains=product_name)
        if products.count() == 1:
            product = products.first()
        elif products.count() > 1:
            names = ', '.join([p.product_name for p in products])
            return {'success': False, 'message': f'Multiple products matched: {names}. Be more specific.'}
        else:
            return {'success': False, 'message': f'❌ Product "{product_name}" not found in {shop.name}.'}

    if product.quantity < Decimal(str(quantity)):
        return {'success': False, 'message': f'❌ Insufficient stock! Available: {product.quantity} {product.unit}.'}

    product.quantity -= Decimal(str(quantity))
    if price is not None:
        product.sell_price = Decimal(str(price))
    product.save()

    txn = Transaction.objects.create(
        shop=shop, product=product, transaction_type='SELL',
        quantity=Decimal(str(quantity)),
        price=Decimal(str(price)) if price is not None else product.sell_price,
        created_by=user
    )

    sync_products_to_sheet(shop)
    append_transaction_to_sheet(shop, txn)

    return {
        'success': True,
        'message': f'✅ Stock out: {quantity} {product.unit} of {product.product_name}. Remaining: {product.quantity} {product.unit}.'
    }


# ─── Reports ─────────────────────────────────────────────────────────────────

@login_required
@shop_required
@shop_access_required
def reports(request):
    shop = get_selected_shop(request)
    today = timezone.now().date()
    date_str = request.GET.get('date', today.strftime('%Y-%m-%d'))
    try:
        report_date = datetime.strptime(date_str, '%Y-%m-%d').date()
    except ValueError:
        report_date = today

    transactions = Transaction.objects.filter(shop=shop, date__date=report_date).select_related('product')
    sell_txns = transactions.filter(transaction_type='SELL')
    buy_txns = transactions.filter(transaction_type='BUY')

    total_stock_out = sum(float(t.quantity) for t in sell_txns)
    total_stock_in = sum(float(t.quantity) for t in buy_txns)

    # Product-wise summary
    product_summary = {}
    for txn in transactions:
        pname = txn.product.product_name
        if pname not in product_summary:
            product_summary[pname] = {'sold': 0, 'bought': 0, 'unit': txn.product.unit}
        if txn.transaction_type == 'SELL':
            product_summary[pname]['sold'] += float(txn.quantity)
        else:
            product_summary[pname]['bought'] += float(txn.quantity)

    # Total stock value now
    total_stock_value = sum(float(p.stock_value) for p in Product.objects.filter(shop=shop))

    context = {
        'shop': shop,
        'report_date': report_date,
        'transactions': transactions,
        'sell_txns': sell_txns,
        'buy_txns': buy_txns,
        'total_stock_out': total_stock_out,
        'total_stock_in': total_stock_in,
        'product_summary': product_summary,
        'total_stock_value': total_stock_value,
    }
    return render(request, 'core/reports.html', context)


# ─── Category Management ──────────────────────────────────────────────────────

@login_required
@shop_required
@shop_access_required
def category_list(request):
    shop = get_selected_shop(request)
    if request.method == 'POST':
        name = request.POST.get('name')
        desc = request.POST.get('description', '')
        if name:
            Category.objects.get_or_create(shop=shop, name=name, defaults={'description': desc})
            messages.success(request, f'Category "{name}" created.')
        return redirect('category_list')

    categories = Category.objects.filter(shop=shop)
    return render(request, 'core/category_list.html', {
        'categories': categories,
        'shop': shop
    })


# ─── API Endpoints ───────────────────────────────────────────────────────────

@login_required
@shop_required
def api_products(request):
    shop = get_selected_shop(request)
    products = Product.objects.filter(shop=shop).values(
        'id', 'product_name', 'company_name', 'quantity', 'unit', 'buy_price', 'sell_price', 'last_updated'
    )
    return JsonResponse({'products': list(products)})


@login_required
@shop_required
def api_stats(request):
    shop = get_selected_shop(request)
    products = Product.objects.filter(shop=shop)
    low_stock_count = products.filter(quantity__lte=5).count()
    total_stock_value = sum(float(p.stock_value) for p in products)

    return JsonResponse({
        'total_products': products.count(),
        'low_stock_count': low_stock_count,
        'total_stock_value': total_stock_value,
    })
