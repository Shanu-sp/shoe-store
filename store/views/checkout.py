from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from store.forms import CheckoutForm
from store.models import Order
from store.services.cart import CartService
from store.services.orders import OrderError, create_order_from_cart


@login_required
def checkout(request):
    cart = CartService(request)
    summary = cart.summary()
    if not summary['items']:
        messages.warning(request, 'Your cart is empty. Add shoes before checking out.')
        return redirect('store:product_list')

    initial = {'full_name': request.user.get_full_name() or request.user.username}
    form = CheckoutForm(request.POST or None, initial=initial)

    if request.method == 'POST' and form.is_valid():
        try:
            order = create_order_from_cart(request.user, form.cleaned_data, cart)
        except OrderError as exc:
            messages.error(request, str(exc))
            return redirect('store:cart')

        request.session['last_order_number'] = order.order_number
        return redirect('store:order_success')

    return render(
        request,
        'store/cart/checkout.html',
        {
            'form': form,
            **summary,
        },
    )


@login_required
def order_success(request):
    order_number = request.session.get('last_order_number')
    order = None
    if order_number:
        order = (
            Order.objects.filter(order_number=order_number, user=request.user)
            .prefetch_related('items__product')
            .first()
        )
    if not order:
        order = (
            Order.objects.filter(user=request.user)
            .prefetch_related('items__product')
            .first()
        )
    return render(request, 'store/cart/order_success.html', {'order': order})


@login_required
def profile(request):
    orders = (
        Order.objects.filter(user=request.user)
        .prefetch_related('items__product')
        .order_by('-created_at')
    )
    return render(request, 'store/account/profile.html', {'orders': orders})


@login_required
def order_detail(request, order_number):
    order = get_object_or_404(
        Order.objects.prefetch_related('items__product'),
        order_number=order_number,
        user=request.user,
    )
    return render(request, 'store/cart/order_detail.html', {'order': order})
