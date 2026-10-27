from django import template
from decimal import Decimal, InvalidOperation

register = template.Library()

@register.filter
def monnaie(value, symbole="FC"):
    """Formate un montant en CDF: ex. 12500 -> 12 500 FC"""
    try:
        v = Decimal(str(value))
        # Format with thousand separator
        parts = f"{v:,.0f}".replace(",", " ")
        return f"{parts} {symbole}"
    except (InvalidOperation, TypeError, ValueError):
        return f"0 {symbole}"
