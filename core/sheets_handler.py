"""
Google Sheets Handler for Padmani Stores
Auto-syncs product inventory and transactions to Google Sheets.
"""

import logging
from datetime import datetime

logger = logging.getLogger(__name__)


def _get_sheets_service():
    """Create and return Google Sheets API service."""
    try:
        from google.oauth2.service_account import Credentials
        from googleapiclient.discovery import build
        from django.conf import settings
        import os

        sa_file = settings.GOOGLE_SERVICE_ACCOUNT_FILE
        if not os.path.exists(sa_file):
            logger.warning(f"Service account file not found: {sa_file}")
            return None

        scopes = ['https://www.googleapis.com/auth/spreadsheets']
        creds = Credentials.from_service_account_file(sa_file, scopes=scopes)
        service = build('sheets', 'v4', credentials=creds)
        return service
    except Exception as e:
        logger.warning(f"Google Sheets service unavailable: {e}")
        return None


def _get_sheet_id(shop):
    """Get the Google Sheet ID for a given shop."""
    from django.conf import settings
    if shop.slug == 'rang_sagar':
        return settings.GOOGLE_SHEET_ID_RANG_SAGAR
    elif shop.slug == 'unnati':
        return settings.GOOGLE_SHEET_ID_UNNATI
    return None


def _ensure_sheets_exist(service, spreadsheet_id):
    """Ensure 'Products' and 'Transactions' sheets/tabs exist."""
    try:
        spreadsheet = service.spreadsheets().get(spreadsheetId=spreadsheet_id).execute()
        existing = {s['properties']['title'] for s in spreadsheet.get('sheets', [])}
        requests = []
        for tab in ['Products', 'Transactions']:
            if tab not in existing:
                requests.append({
                    'addSheet': {
                        'properties': {'title': tab}
                    }
                })
        if requests:
            service.spreadsheets().batchUpdate(
                spreadsheetId=spreadsheet_id,
                body={'requests': requests}
            ).execute()
    except Exception as e:
        logger.error(f"Error ensuring sheets exist: {e}")


def sync_products_to_sheet(shop):
    """
    Rewrite the Products tab with the current inventory.
    Called after every product add/edit/delete.
    """
    try:
        service = _get_sheets_service()
        sheet_id = _get_sheet_id(shop)

        if not service or not sheet_id:
            logger.info("Google Sheets not configured — skipping sync.")
            return True, "Sheets not configured (skipped)"

        _ensure_sheets_exist(service, sheet_id)

        from .models import Product
        products = Product.objects.filter(shop=shop).select_related('category').order_by('product_name')

        # Build rows
        headers = [
            ['#', 'Product Name', 'Company', 'Category', 'Unit',
             'Quantity', 'Buy Price (₹)', 'Sell Price (₹)', 'Stock Value (₹)', 'Last Updated']
        ]
        rows = []
        for i, p in enumerate(products, 1):
            rows.append([
                i,
                p.product_name,
                p.company_name or '',
                p.category.name if p.category else '',
                p.unit or 'pcs',
                float(p.quantity),
                float(p.buy_price),
                float(p.sell_price),
                float(p.stock_value),
                p.last_updated.strftime('%d-%m-%Y %H:%M'),
            ])

        # Add total row
        total_value = sum(float(p.stock_value) for p in products)
        rows.append(['', '', '', '', 'TOTAL', '', '', '', total_value, ''])

        all_data = headers + rows

        # Clear and rewrite
        service.spreadsheets().values().clear(
            spreadsheetId=sheet_id,
            range='Products!A:Z'
        ).execute()

        service.spreadsheets().values().update(
            spreadsheetId=sheet_id,
            range='Products!A1',
            valueInputOption='USER_ENTERED',
            body={'values': all_data}
        ).execute()

        logger.info(f"Products synced to Google Sheet for {shop.name}")
        return True, f"Synced {len(rows)-1} products to Google Sheet."

    except Exception as e:
        logger.error(f"Error syncing products to sheet: {e}")
        return False, str(e)


def append_transaction_to_sheet(shop, transaction):
    """
    Append a single transaction row to the Transactions tab.
    Called after every buy/sell action.
    """
    try:
        service = _get_sheets_service()
        sheet_id = _get_sheet_id(shop)

        if not service or not sheet_id:
            logger.info("Google Sheets not configured — skipping transaction append.")
            return True, "Sheets not configured (skipped)"

        _ensure_sheets_exist(service, sheet_id)

        # Check if header exists
        result = service.spreadsheets().values().get(
            spreadsheetId=sheet_id,
            range='Transactions!A1:A1'
        ).execute()

        if not result.get('values'):
            # Write header first
            service.spreadsheets().values().append(
                spreadsheetId=sheet_id,
                range='Transactions!A1',
                valueInputOption='USER_ENTERED',
                body={'values': [['#', 'Date', 'Type', 'Product', 'Quantity', 'Unit', 'Price (₹)', 'Total (₹)', 'Notes', 'By']]}
            ).execute()

        # Get next row number
        count_result = service.spreadsheets().values().get(
            spreadsheetId=sheet_id,
            range='Transactions!A:A'
        ).execute()
        row_num = len(count_result.get('values', [])) + 1

        row = [
            row_num - 1,  # serial (minus header)
            transaction.date.strftime('%d-%m-%Y %H:%M'),
            'Stock In' if transaction.transaction_type == 'BUY' else 'Stock Out',
            transaction.product.product_name,
            float(transaction.quantity),
            transaction.product.unit or 'pcs',
            float(transaction.price),
            float(transaction.total_amount),
            transaction.notes or '',
            transaction.created_by.email if transaction.created_by else '',
        ]

        service.spreadsheets().values().append(
            spreadsheetId=sheet_id,
            range='Transactions!A1',
            valueInputOption='USER_ENTERED',
            body={'values': [row]}
        ).execute()

        return True, "Transaction logged to Google Sheet."

    except Exception as e:
        logger.error(f"Error appending transaction to sheet: {e}")
        return False, str(e)
