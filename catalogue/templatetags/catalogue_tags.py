from django import template

register = template.Library()

@register.filter
def split(value, sep=","):
    """Split a string by separator. Usage: "a,b,c"|split:"," """
    return value.split(sep)
