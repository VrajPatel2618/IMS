from django import template

register = template.Library()


@register.filter
def split(value, delimiter=','):
    """Split a string by delimiter. Usage: {{ value|split:"," }}"""
    return value.split(delimiter)


@register.filter
def mul(value, arg):
    """Multiply value by arg. Usage: {{ value|mul:arg }}"""
    try:
        return float(value) * float(arg)
    except (TypeError, ValueError):
        return 0


@register.filter
def currency(value):
    """Format as Indian currency. Usage: {{ value|currency }}"""
    try:
        return f"₹{float(value):,.2f}"
    except (TypeError, ValueError):
        return "₹0.00"
