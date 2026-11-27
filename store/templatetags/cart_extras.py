from django import template

register = template.Library()


@register.filter
def get_item(dictionary, key):
    if isinstance(dictionary, dict):
        return dictionary.get(str(key), 0)
    return 0


@register.simple_tag(takes_context=True)
def query_transform(context, **kwargs):
    """Preserve existing GET query parameters while updating specific keys."""
    query = context['request'].GET.copy()
    for k, v in kwargs.items():
        if v is None or v == '':
            query.pop(k, None)
        else:
            query[k] = str(v)
    return query.urlencode()
