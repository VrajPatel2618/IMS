"""
AI Command Parser for Padmani Stores
Parses natural language commands into structured intents (BUY / SELL / REPORT / QUERY)
"""

import re


# Common unit words to ignore
UNIT_WORDS = {'piece', 'pieces', 'pcs', 'pc', 'dozen', 'box', 'boxes', 'pack', 'packs',
              'kg', 'gm', 'gram', 'grams', 'litre', 'liter', 'ml', 'unit', 'units'}

# Intent keyword maps
BUY_KEYWORDS = [
    r'\b(purchased?|buying|bought|add(?:ed)?|received?|incoming?|stocked?|got|get)\b',
    r'\b(purchase|buy|add|receive|stock|restock|re-stock)\b',
]

SELL_KEYWORDS = [
    r'\b(sold?|selling|sell|sale|give|gave|issued?|dispatched?|delivered?|out)\b',
    r'\b(customer|sold to|bech|diya)\b',
]

REPORT_KEYWORDS = [
    r'\b(report|summary|total|show|display|list|view)\b',
    r'\b(stock report|sales report|daily report|inventory)\b',
]

QUERY_KEYWORDS = [
    r'\b(how (?:much|many)|what(?:\'s| is)(?: the)?|remaining|available|left|balance|current)\b',
    r'\b(kitna|kitni|kya|check)\b',
]


def normalize_text(text: str) -> str:
    """Lowercase and strip extra whitespace."""
    return re.sub(r'\s+', ' ', text.strip().lower())


def detect_intent(text: str) -> str:
    """Detect intent from natural language text."""
    text_lower = normalize_text(text)

    for pattern in REPORT_KEYWORDS:
        if re.search(pattern, text_lower):
            # Check if it's specifically asking for a report
            if re.search(r'\b(report|summary|daily|sales report|stock report)\b', text_lower):
                return 'REPORT'

    for pattern in BUY_KEYWORDS:
        if re.search(pattern, text_lower):
            return 'BUY'

    for pattern in SELL_KEYWORDS:
        if re.search(pattern, text_lower):
            return 'SELL'

    for pattern in QUERY_KEYWORDS:
        if re.search(pattern, text_lower):
            return 'QUERY'

    for pattern in REPORT_KEYWORDS:
        if re.search(pattern, text_lower):
            return 'REPORT'

    return 'UNKNOWN'


def extract_number(text: str):
    """Extract first number (int or float) from text."""
    match = re.search(r'\d+(?:\.\d+)?', text)
    if match:
        val = match.group()
        return float(val) if '.' in val else int(val)
    return None


def extract_quantity_and_price(text: str):
    """
    Extract quantity and price from text.
    Patterns like:
    - "20 lux soap at 18"
    - "5 units of dove at 25 rupees"
    - "add 10 colgate 50"
    """
    text_lower = normalize_text(text)
    quantity = None
    price = None

    # Pattern: number ... at/@ ... number
    at_pattern = re.search(
        r'(\d+(?:\.\d+)?)\s+[a-z\s]+(?:at|@|for|rs\.?|rupees?|price)[\s:]*(\d+(?:\.\d+)?)',
        text_lower
    )
    if at_pattern:
        quantity = float(at_pattern.group(1))
        price = float(at_pattern.group(2))
        return quantity, price

    # Pattern: two standalone numbers
    numbers = re.findall(r'\d+(?:\.\d+)?', text_lower)
    if len(numbers) >= 2:
        quantity = float(numbers[0])
        price = float(numbers[1])
    elif len(numbers) == 1:
        quantity = float(numbers[0])

    return quantity, price


def extract_product_name(text: str) -> str:
    """
    Extract product name from command text.
    Strategy: remove intent verbs, numbers, price indicators, and clean up.
    """
    text_lower = normalize_text(text)

    # Remove intent words
    remove_patterns = [
        r'\b(add(?:ed)?|purchased?|buying|bought|sold?|selling|sell|bech|diya|give|gave|received?|stocked?|got)\b',
        r'\b(show|display|list|view|report|summary|check)\b',
        r'\b(at|@|for|rs\.?|rupees?|price|rate|quantity|qty|pieces?|pcs?|units?|kg|gm|gram|litre|liter|ml)\b',
        r'\b(the|a|an|of|in|to|from|me|please|kindly)\b',
        r'\d+(?:\.\d+)?',   # numbers
    ]
    result = text_lower
    for pattern in remove_patterns:
        result = re.sub(pattern, ' ', result)

    # Clean whitespace
    result = re.sub(r'\s+', ' ', result).strip()

    # Title-case
    if result:
        return result.title()
    return ''


def parse_command(text: str) -> dict:
    """
    Main entry point. Returns a dict with:
    {
        'intent': 'BUY' | 'SELL' | 'REPORT' | 'QUERY' | 'UNKNOWN',
        'product_name': str or None,
        'quantity': number or None,
        'price': number or None,
        'raw_text': str,
        'error': str or None,
    }
    """
    result = {
        'intent': 'UNKNOWN',
        'product_name': None,
        'quantity': None,
        'price': None,
        'raw_text': text,
        'error': None,
    }

    if not text or not text.strip():
        result['error'] = 'Empty command.'
        return result

    intent = detect_intent(text)
    result['intent'] = intent

    if intent in ('REPORT', 'QUERY'):
        # For QUERY, try to extract product name if asking about specific product
        product = extract_product_name(text)
        if product:
            result['product_name'] = product
        return result

    if intent in ('BUY', 'SELL'):
        quantity, price = extract_quantity_and_price(text)
        product = extract_product_name(text)

        result['quantity'] = quantity
        result['price'] = price
        result['product_name'] = product if product else None

        # Validations
        if not product:
            result['error'] = 'Could not extract product name. Please specify it clearly.'
        if quantity is None:
            result['error'] = (result['error'] or '') + ' Quantity not found.'
        if price is None and intent == 'SELL':
            result['error'] = (result['error'] or '') + ' Price not found.'

        return result

    # UNKNOWN intent
    result['error'] = (
        'Could not understand the command. Try: "Add 20 Lux soap at 18" or '
        '"Sold 5 Dove at 25" or "Show stock report".'
    )
    return result


def generate_report_response(products, transactions_today):
    """Generate a text summary for stock report."""
    lines = ['📦 Stock Report:\n']
    if not products:
        return 'No products found in stock.'

    total_value = 0
    for p in products:
        val = float(p.quantity) * float(p.buy_price)
        total_value += val
        status = '🔴 LOW' if p.quantity <= 5 else '🟢 OK'
        lines.append(
            f"  {p.product_name}: {p.quantity} units | Buy: ₹{p.buy_price} | Sell: ₹{p.sell_price} | {status}"
        )

    lines.append(f'\n💰 Total Inventory Value: ₹{total_value:.2f}')
    if transactions_today:
        lines.append(f'\n📊 Transactions Today: {len(transactions_today)}')
        sell_total = sum(float(t.quantity) * float(t.price) for t in transactions_today if t.transaction_type == 'SELL')
        if sell_total:
            lines.append(f'💵 Today\'s Sales: ₹{sell_total:.2f}')

    return '\n'.join(lines)
