import json
from decimal import Decimal
from datetime import date, datetime

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib import messages
from django.http import JsonResponse
from django.views.decorators.http import require_POST, require_GET
from django.views.decorators.csrf import csrf_exempt
from django.utils import timezone
from django.db.models import Sum, Count, Q
from django.utils.decorators import method_decorator

from .models import Shop, UserProfile, Product, Transaction, AICommandLog, Category, Invoice, InvoiceItem
from .ai_parser import parse_command, generate_report_response
from .excel_handler import sync_products_to_excel, sync_transactions_to_excel, export_daily_report_excel


# ─── Helpers ────────────────────────────────────────────────────────────────

def get_selected_shop(request):
    """Get currently selected Shop object from session."""
    shop_slug = request.session.get('selected_shop')
    if not shop_slug:
        return None
    return Shop.objects.filter(slug=shop_slug).first()


def get_user_role(request):
    """Return 'admin', 'owner', or 'staff' for the current user."""
    if request.user.is_superuser:
        return 'admin'
    try:
        return request.user.profile.role  # 'owner' or 'staff'
    except Exception:
        return 'staff'


def can_edit_stock(request):
    """Returns True if user is admin or owner (not staff)."""
    return get_user_role(request) in ('admin', 'owner')


def shop_required(view_func):
    """Decorator: redirect to shop selection if no shop in session."""
    def wrapper(request, *args, **kwargs):
        if not request.session.get('selected_shop'):
            return redirect('select_shop')
        return view_func(request, *args, **kwargs)
    wrapper.__name__ = view_func.__name__
    return wrapper


def owner_required(view_func):
    """Decorator: block staff from accessing owner-only views."""
    def wrapper(request, *args, **kwargs):
        if not can_edit_stock(request):
            messages.error(request, '⛔ Access denied. Only owners can perform this action.')
            return redirect('product_list')
        return view_func(request, *args, **kwargs)
    wrapper.__name__ = view_func.__name__
    return wrapper


# ─── Shop Selection ──────────────────────────────────────────────────────────

def select_shop(request):
    """Shop selection page."""
    if request.method == 'POST':
        shop_slug = request.POST.get('shop')
        shop = Shop.objects.filter(slug=shop_slug).first()
        if shop:
            request.session['selected_shop'] = shop_slug
            # If already logged in and belongs to this shop, go to dashboard
            if request.user.is_authenticated:
                try:
                    profile = request.user.profile
                    if profile.shop == shop or request.user.is_superuser:
                        return redirect('dashboard')
                except UserProfile.DoesNotExist:
                    pass
            return redirect('login')
        else:
            messages.error(request, 'Invalid shop selected.')

    shops = Shop.objects.all()
    return render(request, 'core/select_shop.html', {'shops': shops})


# ─── Authentication ──────────────────────────────────────────────────────────

@shop_required
def login_view(request):
    """Login page filtered by selected shop."""
    shop = get_selected_shop(request)

    if request.user.is_authenticated:
        return redirect('dashboard')

    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')
        user = authenticate(request, username=username, password=password)

        if user is not None:
            # Superuser can access any shop
            if user.is_superuser:
                login(request, user)
                return redirect('dashboard')

            # Check if user belongs to selected shop
            try:
                profile = user.profile
                if profile.shop == shop:
                    login(request, user)
                    return redirect('dashboard')
                else:
                    messages.error(request, f'You are not authorized for {shop.name}.')
            except UserProfile.DoesNotExist:
                messages.error(request, 'User profile not configured. Contact admin.')
        else:
            messages.error(request, 'Invalid username or password.')

    return render(request, 'core/login.html', {'shop': shop})


@login_required
def logout_view(request):
    logout(request)
    request.session.flush()
    return redirect('select_shop')


@login_required
@shop_required
def change_password(request):
    shop = get_selected_shop(request)
    if request.method == 'POST':
        form = PasswordChangeForm(request.user, request.POST)
        if form.is_valid():
            user = form.save()
            update_session_auth_hash(request, user)  # Keep logged in
            messages.success(request, 'Your password was successfully updated!')
            return redirect('dashboard')
        else:
            messages.error(request, 'Please correct the error below.')
    else:
        form = PasswordChangeForm(request.user)
    
    return render(request, 'core/change_password.html', {
        'form': form,
        'shop': shop,
        'can_edit': can_edit_stock(request),
        'user_role': get_user_role(request)
    })


# ─── Dashboard ───────────────────────────────────────────────────────────────

@login_required
@shop_required
def dashboard(request):
    """Main dashboard view."""
    shop = get_selected_shop(request)

    # Security: ensure user belongs to this shop (unless superuser)
    if not request.user.is_superuser:
        try:
            profile = request.user.profile
            if profile.shop != shop:
                messages.error(request, 'Access denied for this shop.')
                return redirect('select_shop')
        except UserProfile.DoesNotExist:
            return redirect('select_shop')

    products = Product.objects.filter(shop=shop).order_by('product_name')
    today = timezone.now().date()
    today_transactions = Transaction.objects.filter(shop=shop, date__date=today)
    today_sales = today_transactions.filter(transaction_type='SELL').aggregate(
        total=Sum('quantity'), amount=Sum('price'))
    recent_transactions = Transaction.objects.filter(shop=shop).select_related('product')[:10]
    ai_logs = AICommandLog.objects.filter(shop=shop)[:5]

    low_stock = products.filter(quantity__lte=5)
    total_products = products.count()
    total_inventory_value = sum(float(p.stock_value) for p in products)

    context = {
        'shop': shop,
        'products': products,
        'today_transactions': today_transactions,
        'today_sales': today_sales,
        'recent_transactions': recent_transactions,
        'ai_logs': ai_logs,
        'low_stock': low_stock,
        'total_products': total_products,
        'total_inventory_value': total_inventory_value,
        'today': today,
        'can_edit': can_edit_stock(request),
        'user_role': get_user_role(request),
    }
    return render(request, 'core/dashboard.html', context)


# ─── Product CRUD ────────────────────────────────────────────────────────────

@login_required
@shop_required
def product_list(request):
    shop = get_selected_shop(request)
    products = Product.objects.filter(shop=shop).order_by('product_name')
    return render(request, 'core/product_list.html', {
        'shop': shop,
        'products': products,
        'can_edit': can_edit_stock(request),
        'user_role': get_user_role(request),
    })


@login_required
@shop_required
@owner_required
def product_add(request):
    shop = get_selected_shop(request)
    categories = Category.objects.filter(shop=shop)

    if request.method == 'POST':
        product_name = request.POST.get('product_name', '').strip()
        company_name = request.POST.get('company_name', '').strip()
        quantity = request.POST.get('quantity', 0)
        buy_price = request.POST.get('buy_price', 0)
        sell_price = request.POST.get('sell_price', 0)
        category_id = request.POST.get('category_id')

        category = None
        if category_id:
            category = get_object_or_404(Category, pk=category_id, shop=shop)

        if not product_name:
            messages.error(request, 'Product name is required.')
        else:
            product, created = Product.objects.get_or_create(
                shop=shop, product_name=product_name,
                defaults={
                    'category': category,
                    'company_name': company_name,
                    'quantity': quantity,
                    'buy_price': buy_price,
                    'sell_price': sell_price,
                }
            )
            if not created:
                product.category = category
                product.company_name = company_name
                product.quantity = quantity
                product.buy_price = buy_price
                product.sell_price = sell_price
                product.save()
                messages.success(request, f'Product "{product_name}" updated.')
            else:
                messages.success(request, f'Product "{product_name}" added.')

            sync_products_to_excel(shop)
            return redirect('product_list')

    return render(request, 'core/product_form.html', {
        'shop': shop, 
        'product': None, 
        'categories': categories,
        'can_edit': can_edit_stock(request),
        'user_role': get_user_role(request)
    })


@login_required
@shop_required
@owner_required
def product_edit(request, pk):
    shop = get_selected_shop(request)
    product = get_object_or_404(Product, pk=pk, shop=shop)
    categories = Category.objects.filter(shop=shop)

    if request.method == 'POST':
        product.product_name = request.POST.get('product_name', product.product_name).strip()
        product.company_name = request.POST.get('company_name', product.company_name).strip()
        product.quantity = request.POST.get('quantity', product.quantity)
        product.buy_price = request.POST.get('buy_price', product.buy_price)
        product.sell_price = request.POST.get('sell_price', product.sell_price)
        
        category_id = request.POST.get('category_id')
        if category_id:
            product.category = get_object_or_404(Category, pk=category_id, shop=shop)
        else:
            product.category = None

        product.save()
        sync_products_to_excel(shop)
        messages.success(request, f'Product "{product.product_name}" updated.')
        return redirect('product_list')

    return render(request, 'core/product_form.html', {
        'shop': shop, 
        'product': product,
        'categories': categories,
        'can_edit': can_edit_stock(request),
        'user_role': get_user_role(request)
    })


@login_required
@shop_required
@owner_required
def product_delete(request, pk):
    shop = get_selected_shop(request)
    product = get_object_or_404(Product, pk=pk, shop=shop)
    if request.method == 'POST':
        name = product.product_name
        product.delete()
        sync_products_to_excel(shop)
        messages.success(request, f'Product "{name}" deleted.')
    return redirect('product_list')


# ─── AI Command ──────────────────────────────────────────────────────────────

@login_required
@shop_required
@require_POST
def ai_command(request):
    """Process AI natural language command."""
    shop = get_selected_shop(request)

    # Staff can use REPORT and QUERY but NOT BUY/SELL
    user_can_edit = can_edit_stock(request)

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
            if not user_can_edit:
                response_text = '⛔ Staff cannot add stock. Only owners can use BUY commands.'
                success = False
            else:
                result = _handle_buy(shop, parsed, request.user)
                response_text = result['message']
                success = result['success']

        elif intent == 'SELL':
            if not user_can_edit:
                response_text = '⛔ Staff cannot record sales. Only owners can use SELL commands.'
                success = False
            else:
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
                        lines.append(f'📦 {p.product_name}: {p.quantity} units in stock (Buy: ₹{p.buy_price}, Sell: ₹{p.sell_price})')
                    response_text = '\n'.join(lines)
                else:
                    response_text = f'❌ Product "{product_name}" not found.'
            else:
                total = Product.objects.filter(shop=shop).count()
                response_text = f'📦 {shop.name} has {total} product(s) in inventory.'
            success = True

        else:
            response_text = parsed.get('error') or 'Command not understood. Try: "Add 20 Lux soap at 18"'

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

    # Find or create product
    product = Product.objects.filter(shop=shop, product_name__iexact=product_name).first()
    if not product:
        product = Product.objects.create(
            shop=shop,
            product_name=product_name.title(),
            quantity=Decimal('0'),
            buy_price=Decimal(str(price)) if price is not None else Decimal('0'),
            sell_price=Decimal('0'),
        )

    # Update buy price if provided
    if price is not None:
        product.buy_price = Decimal(str(price))
    product.quantity += Decimal(str(quantity))
    product.save()

    # Record transaction
    Transaction.objects.create(
        shop=shop, product=product, transaction_type='BUY',
        quantity=Decimal(str(quantity)), price=Decimal(str(price)) if price is not None else product.buy_price, created_by=user
    )

    sync_products_to_excel(shop)
    sync_transactions_to_excel(shop)

    return {
        'success': True,
        'message': f'✅ Added {quantity} units of {product.product_name}. New stock: {product.quantity} units.'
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
        # Try partial match
        products = Product.objects.filter(shop=shop, product_name__icontains=product_name)
        if products.count() == 1:
            product = products.first()
        elif products.count() > 1:
            names = ', '.join([p.product_name for p in products])
            return {'success': False, 'message': f'Multiple products matched: {names}. Be more specific.'}
        else:
            return {'success': False, 'message': f'❌ Product "{product_name}" not found in {shop.name}.'}

    if product.quantity < Decimal(str(quantity)):
        return {'success': False, 'message': f'❌ Insufficient stock! Available: {product.quantity} units.'}

    product.quantity -= Decimal(str(quantity))
    if price is not None:
        product.sell_price = Decimal(str(price))
    product.save()

    Transaction.objects.create(
        shop=shop, product=product, transaction_type='SELL',
        quantity=Decimal(str(quantity)), price=Decimal(str(price)) if price is not None else product.sell_price, created_by=user
    )

    sync_products_to_excel(shop)
    sync_transactions_to_excel(shop)

    return {
        'success': True,
        'message': f'✅ Sold {quantity} units of {product.product_name} at ₹{price or product.sell_price}. Remaining: {product.quantity} units.'
    }


# ─── Reports ─────────────────────────────────────────────────────────────────

@login_required
@shop_required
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

    total_sales = sum(float(t.total_amount) for t in sell_txns)
    total_purchases = sum(float(t.total_amount) for t in buy_txns)
    net = total_sales - total_purchases

    # Product-wise summary
    product_summary = {}
    for txn in transactions:
        pname = txn.product.product_name
        if pname not in product_summary:
            product_summary[pname] = {'sold': 0, 'bought': 0, 'sales_amount': 0, 'purchase_amount': 0}
        if txn.transaction_type == 'SELL':
            product_summary[pname]['sold'] += float(txn.quantity)
            product_summary[pname]['sales_amount'] += float(txn.total_amount)
        else:
            product_summary[pname]['bought'] += float(txn.quantity)
            product_summary[pname]['purchase_amount'] += float(txn.total_amount)

    context = {
        'shop': shop,
        'report_date': report_date,
        'transactions': transactions,
        'sell_txns': sell_txns,
        'buy_txns': buy_txns,
        'total_sales': total_sales,
        'total_purchases': total_purchases,
        'net': net,
        'product_summary': product_summary,
    }
    return render(request, 'core/reports.html', context)


@login_required
@shop_required
def download_excel(request):
    """Download/sync Excel file for current shop."""
    shop = get_selected_shop(request)
    ok1, msg1 = sync_products_to_excel(shop)
    ok2, msg2 = sync_transactions_to_excel(shop)
    if ok1:
        messages.success(request, f'Excel updated: {msg1}')
    else:
        messages.error(request, msg1)
    return redirect('dashboard')


# ─── API Endpoints ───────────────────────────────────────────────────────────

@login_required
@shop_required
def api_products(request):
    """JSON list of products for current shop."""
    shop = get_selected_shop(request)
    products = Product.objects.filter(shop=shop).values(
        'id', 'product_name', 'company_name', 'quantity', 'buy_price', 'sell_price', 'last_updated'
    )
    return JsonResponse({'products': list(products)})


@login_required
@shop_required
def api_stats(request):
    """Dashboard stats API."""
    shop = get_selected_shop(request)
    today = timezone.now().date()
    today_sells = Transaction.objects.filter(shop=shop, date__date=today, transaction_type='SELL')
    total_sales = float(today_sells.aggregate(total=Sum('price'))['total'] or 0)
    products = Product.objects.filter(shop=shop)
    low_stock_count = products.filter(quantity__lte=5).count()
    total_inv_value = sum(float(p.stock_value) for p in products)

    return JsonResponse({
        'total_products': products.count(),
        'today_sales': total_sales,
        'low_stock_count': low_stock_count,
        'total_inventory_value': total_inv_value,
    })


# ─── POS & Billing ──────────────────────────────────────────────────────────

@login_required
@shop_required
def pos_billing(request):
    """Render the Point of Sale interface."""
    shop = get_selected_shop(request)
    products = Product.objects.filter(shop=shop).order_by('product_name')
    return render(request, 'core/pos.html', {
        'shop': shop,
        'products': products,
        'can_edit': can_edit_stock(request),
        'user_role': get_user_role(request),
    })

@login_required
@shop_required
@owner_required
@require_POST
def pos_checkout(request):
    """Process a POS checkout, creating an Invoice and Transactions."""
    shop = get_selected_shop(request)
    try:
        data = json.loads(request.body)
        items = data.get('items', [])
        customer_name = data.get('customer_name', '')
        customer_phone = data.get('customer_phone', '')
        
        if not items:
            return JsonResponse({'success': False, 'error': 'Cart is empty.'})

        # Calculate total and validate stock
        total_amount = Decimal('0.00')
        product_updates = []
        for item in items:
            product = get_object_or_404(Product, pk=item['product_id'], shop=shop)
            qty = Decimal(str(item['quantity']))
            if qty <= 0:
                continue
            if product.quantity < qty:
                return JsonResponse({'success': False, 'error': f'Not enough stock for {product.product_name}'})
            
            price = product.sell_price
            total_amount += qty * price
            product_updates.append({'product': product, 'qty': qty, 'price': price})

        # Create Invoice
        invoice = Invoice.objects.create(
            shop=shop,
            customer_name=customer_name,
            customer_phone=customer_phone,
            total_amount=total_amount,
            created_by=request.user
        )

        transactions_to_create = []
        for update in product_updates:
            product = update['product']
            qty = update['qty']
            price = update['price']
            
            # Deduct stock
            product.quantity -= qty
            product.save()

            # Create InvoiceItem
            InvoiceItem.objects.create(
                invoice=invoice,
                product=product,
                quantity=qty,
                price_at_time_of_sale=price
            )

            # Create Transaction so it appears in standard reports
            transactions_to_create.append(Transaction(
                shop=shop,
                product=product,
                transaction_type='SELL',
                quantity=qty,
                price=price,
                notes=f'Invoice #{invoice.id}',
                created_by=request.user
            ))

        Transaction.objects.bulk_create(transactions_to_create)

        # Sync Excel
        sync_products_to_excel(shop)
        sync_transactions_to_excel(shop)

        return JsonResponse({'success': True, 'invoice_id': invoice.id})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)})

@login_required
@shop_required
def print_invoice(request, invoice_id):
    """Render a printable HTML invoice."""
    shop = get_selected_shop(request)
    invoice = get_object_or_404(Invoice, pk=invoice_id, shop=shop)
    items = invoice.items.all()
    return render(request, 'core/invoice_print.html', {
        'shop': shop,
        'invoice': invoice,
        'items': items
    })
