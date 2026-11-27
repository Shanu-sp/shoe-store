from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from store.models import Product
from store.services.cart import CartService


def cart_view(request):
    summary = CartService(request).summary()
    return render(request, 'store/cart/cart.html', summary)


@require_POST
def add_to_cart(request, pk):
    product = get_object_or_404(Product, pk=pk, is_active=True)
    size = request.POST.get('size', '').strip()
    if not size:
        first_available = product.sizes.filter(stock__gt=0).first()
        size = first_available.size if first_available else ''

    try:
        quantity = int(request.POST.get('quantity', 1))
    except (TypeError, ValueError):
        quantity = 1

    cart = CartService(request)
    ok, msg = cart.add(product, size, quantity)
    if ok:
        messages.success(request, msg)
    else:
        messages.error(request, msg)
        return redirect('store:detail', slug=product.slug)

    if request.POST.get('action') == 'buy_now':
        return redirect('store:checkout')

    next_url = request.POST.get('next')
    if next_url and next_url.startswith('/'):
        return redirect(next_url)
    return redirect('store:cart')


@require_POST
def update_cart(request):
    key = request.POST.get('key', '').strip()
    try:
        quantity = int(request.POST.get('quantity', 1))
    except (TypeError, ValueError):
        quantity = 1

    ok, msg = CartService(request).update(key, quantity)
    if ok:
        messages.success(request, msg)
    else:
        messages.warning(request, msg)
    return redirect('store:cart')


@require_POST
def remove_from_cart(request):
    key = request.POST.get('key', '').strip()
    CartService(request).remove(key)
    messages.info(request, 'Item removed from your cart.')
    return redirect('store:cart')


@require_POST
def apply_coupon(request):
    code = request.POST.get('coupon_code', '')
    ok, msg = CartService(request).apply_coupon(code)
    if ok:
        messages.success(request, msg)
    else:
        messages.error(request, msg)
    next_url = request.POST.get('next')
    if next_url and next_url.startswith('/'):
        return redirect(next_url)
    return redirect('store:cart')
