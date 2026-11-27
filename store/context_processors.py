from allauth.socialaccount.models import SocialApp
from django.contrib.sites.models import Site

from store.models import Brand, Category
from store.services.cart import CartService


def store_navigation(request):
    """Provide global navigation brands, categories, cart count, and OAuth status."""
    brands = Brand.objects.filter(is_active=True).order_by('display_order', 'name')
    categories = Category.objects.all().order_by('display_order', 'name')
    cart_count = CartService(request).item_count()

    google_oauth_enabled = False
    try:
        current_site = Site.objects.get_current(request)
        google_oauth_enabled = SocialApp.objects.filter(
            provider='google', sites=current_site
        ).exists()
    except Exception:
        google_oauth_enabled = False

    return {
        'nav_brands': brands,
        'nav_categories': categories,
        'cart_count': cart_count,
        'google_oauth_enabled': google_oauth_enabled,
    }
