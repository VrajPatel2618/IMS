"""
Excel Integration for Padmani Stores
Reads and writes stock data to Excel files (rang_sagar.xlsx, unnati.xlsx)
"""

import os
from pathlib import Path
from django.conf import settings

try:
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.utils import get_column_letter
    OPENPYXL_AVAILABLE = True
except ImportError:
    OPENPYXL_AVAILABLE = False

SHOP_TO_FILE = {
    'rang_sagar': 'rang_sagar.xlsx',
    'unnati': 'unnati.xlsx',
}

PRODUCT_HEADERS = [
    'Product Name', 'Company Name', 'Quantity', 'Buy Price', 'Sell Price',
    'Stock Value', 'Profit/Unit', 'Last Updated'
]

TRANSACTION_HEADERS = [
    'Date', 'Product', 'Type', 'Quantity', 'Price', 'Total Amount'
]


def get_excel_dir():
    excel_dir = getattr(settings, 'EXCEL_DIR', Path(settings.BASE_DIR) / 'excel_data')
    os.makedirs(excel_dir, exist_ok=True)
    return Path(excel_dir)


def get_excel_path(shop_slug: str) -> Path:
    filename = SHOP_TO_FILE.get(shop_slug, f'{shop_slug}.xlsx')
    return get_excel_dir() / filename


def _style_header_row(ws, row_num, num_cols, color='1E3A5F'):
    """Apply header styling."""
    if not OPENPYXL_AVAILABLE:
        return
    header_fill = PatternFill(start_color=color, end_color=color, fill_type='solid')
    header_font = Font(bold=True, color='FFFFFF', size=11)
    for col in range(1, num_cols + 1):
        cell = ws.cell(row=row_num, column=col)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal='center', vertical='center')


def _auto_width(ws):
    """Auto-fit column widths."""
    if not OPENPYXL_AVAILABLE:
        return
    for column_cells in ws.columns:
        max_length = 0
        col_letter = get_column_letter(column_cells[0].column)
        for cell in column_cells:
            if cell.value:
                max_length = max(max_length, len(str(cell.value)))
        ws.column_dimensions[col_letter].width = min(max_length + 4, 40)


def sync_products_to_excel(shop):
    """
    Write all products of a shop to the Excel file (Products sheet).
    """
    if not OPENPYXL_AVAILABLE:
        return False, 'openpyxl not installed'

    path = get_excel_path(shop.slug)

    # Open existing or create new
    if path.exists():
        wb = openpyxl.load_workbook(path)
    else:
        wb = openpyxl.Workbook()
        # Remove default sheet
        if 'Sheet' in wb.sheetnames:
            del wb['Sheet']

    # Products sheet
    if 'Products' in wb.sheetnames:
        del wb['Products']
    ws = wb.create_sheet('Products', 0)

    # Title row
    ws.merge_cells('A1:H1')
    title_cell = ws['A1']
    title_cell.value = f'Stock Report - {shop.name}'
    title_cell.font = Font(bold=True, size=14, color='1E3A5F')
    title_cell.alignment = Alignment(horizontal='center')

    # Header row
    for col, header in enumerate(PRODUCT_HEADERS, 1):
        ws.cell(row=2, column=col, value=header)
    _style_header_row(ws, 2, len(PRODUCT_HEADERS))

    # Data rows
    products = shop.products.all().order_by('product_name')
    for row_num, product in enumerate(products, 3):
        ws.cell(row=row_num, column=1, value=product.product_name)
        ws.cell(row=row_num, column=2, value=product.company_name)
        ws.cell(row=row_num, column=3, value=float(product.quantity))
        ws.cell(row=row_num, column=4, value=float(product.buy_price))
        ws.cell(row=row_num, column=5, value=float(product.sell_price))
        ws.cell(row=row_num, column=6, value=float(product.stock_value))
        ws.cell(row=row_num, column=7, value=float(product.profit_per_unit))
        ws.cell(row=row_num, column=8, value=product.last_updated.strftime('%Y-%m-%d %H:%M'))

        # Alternate row color
        if row_num % 2 == 0:
            fill = PatternFill(start_color='EBF5FB', end_color='EBF5FB', fill_type='solid')
            for col in range(1, 9):
                ws.cell(row=row_num, column=col).fill = fill

    _auto_width(ws)
    wb.save(path)
    return True, f'Excel synced: {path.name}'


def sync_transactions_to_excel(shop, date=None):
    """
    Write transactions to Excel (Transactions sheet).
    If date provided, only that date's transactions.
    """
    if not OPENPYXL_AVAILABLE:
        return False, 'openpyxl not installed'

    from django.utils import timezone
    path = get_excel_path(shop.slug)

    if path.exists():
        wb = openpyxl.load_workbook(path)
    else:
        wb = openpyxl.Workbook()
        if 'Sheet' in wb.sheetnames:
            del wb['Sheet']

    sheet_name = 'Transactions'
    if date:
        sheet_name = f'Txn_{date.strftime("%Y-%m-%d")}'

    if sheet_name in wb.sheetnames:
        del wb[sheet_name]
    ws = wb.create_sheet(sheet_name)

    # Header
    for col, header in enumerate(TRANSACTION_HEADERS, 1):
        ws.cell(row=1, column=col, value=header)
    _style_header_row(ws, 1, len(TRANSACTION_HEADERS))

    transactions = shop.transactions.select_related('product')
    if date:
        transactions = transactions.filter(date__date=date)
    else:
        transactions = transactions.all()

    for row_num, txn in enumerate(transactions, 2):
        ws.cell(row=row_num, column=1, value=txn.date.strftime('%Y-%m-%d %H:%M'))
        ws.cell(row=row_num, column=2, value=txn.product.product_name)
        ws.cell(row=row_num, column=3, value=txn.transaction_type)
        ws.cell(row=row_num, column=4, value=float(txn.quantity))
        ws.cell(row=row_num, column=5, value=float(txn.price))
        ws.cell(row=row_num, column=6, value=float(txn.total_amount))

        if row_num % 2 == 0:
            fill = PatternFill(start_color='FDFEFE', end_color='FDFEFE', fill_type='solid')
            for col in range(1, 7):
                ws.cell(row=row_num, column=col).fill = fill

    _auto_width(ws)
    wb.save(path)
    return True, f'Transactions synced: {path.name}'


def read_products_from_excel(shop_slug: str) -> list:
    """
    Read product data from Excel file.
    Returns list of dicts.
    """
    if not OPENPYXL_AVAILABLE:
        return []

    path = get_excel_path(shop_slug)
    if not path.exists():
        return []

    wb = openpyxl.load_workbook(path)
    if 'Products' not in wb.sheetnames:
        return []

    ws = wb['Products']
    products = []
    headers = None

    for row in ws.iter_rows(min_row=2, values_only=True):
        if headers is None:
            headers = row
            continue
        if row[0]:  # product name exists
            products.append({
                'product_name': row[0],
                'company_name': row[1] or '',
                'quantity': row[2] or 0,
                'buy_price': row[3] or 0,
                'sell_price': row[4] or 0,
            })
    return products


def export_daily_report_excel(shop, date):
    """Create a dedicated daily report Excel file."""
    if not OPENPYXL_AVAILABLE:
        return False, 'openpyxl not installed'

    from django.utils import timezone
    excel_dir = get_excel_dir()
    filename = f"{shop.slug}_daily_{date.strftime('%Y%m%d')}.xlsx"
    path = excel_dir / filename

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = 'Daily Report'

    # Title
    ws.merge_cells('A1:F1')
    ws['A1'] = f'Daily Report - {shop.name} - {date.strftime("%d %B %Y")}'
    ws['A1'].font = Font(bold=True, size=14, color='1E3A5F')
    ws['A1'].alignment = Alignment(horizontal='center')

    # Transactions
    ws.cell(row=3, column=1, value='TRANSACTIONS')
    ws.cell(row=3, column=1).font = Font(bold=True, size=12)

    for col, header in enumerate(TRANSACTION_HEADERS, 1):
        ws.cell(row=4, column=col, value=header)
    _style_header_row(ws, 4, len(TRANSACTION_HEADERS))

    transactions = shop.transactions.filter(date__date=date).select_related('product')
    total_sales = 0
    total_purchases = 0
    row_num = 5

    for txn in transactions:
        ws.cell(row=row_num, column=1, value=txn.date.strftime('%H:%M'))
        ws.cell(row=row_num, column=2, value=txn.product.product_name)
        ws.cell(row=row_num, column=3, value=txn.transaction_type)
        ws.cell(row=row_num, column=4, value=float(txn.quantity))
        ws.cell(row=row_num, column=5, value=float(txn.price))
        ws.cell(row=row_num, column=6, value=float(txn.total_amount))

        if txn.transaction_type == 'SELL':
            total_sales += float(txn.total_amount)
        else:
            total_purchases += float(txn.total_amount)
        row_num += 1

    # Summary
    row_num += 2
    ws.cell(row=row_num, column=1, value='SUMMARY')
    ws.cell(row=row_num, column=1).font = Font(bold=True, size=12)
    row_num += 1
    ws.cell(row=row_num, column=1, value='Total Sales:')
    ws.cell(row=row_num, column=2, value=total_sales)
    row_num += 1
    ws.cell(row=row_num, column=1, value='Total Purchases:')
    ws.cell(row=row_num, column=2, value=total_purchases)
    row_num += 1
    ws.cell(row=row_num, column=1, value='Net:')
    ws.cell(row=row_num, column=2, value=total_sales - total_purchases)

    _auto_width(ws)
    wb.save(path)
    return True, str(path)
