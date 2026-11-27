from django.db import transaction

from store.models import Order, OrderItem, ProductSize
from store.services.cart import CartService


class OrderError(Exception):
    """Raised when checkout validation or stock reservation fails."""


@transaction.atomic
def create_order_from_cart(user, form_data: dict, cart_service: CartService) -> Order:
    """Validate stock atomically, persist Order + OrderItems, and clear cart."""
    summary = cart_service.summary()
    items = summary['items']
    if not items:
        raise OrderError('Your cart is empty.')

    # Lock inventory rows to prevent race-condition overselling
    for line in items:
        size_row = (
            ProductSize.objects.select_for_update()
            .filter(product=line.product, size=line.size)
            .first()
        )
        if not size_row or size_row.stock < line.quantity:
            avail = size_row.stock if size_row else 0
            raise OrderError(
                f'Insufficient stock for {line.product.name} ({line.size}). Available: {avail}.'
            )

    order = Order.objects.create(
        user=user,
        full_name=form_data['full_name'],
        phone=form_data['phone'],
        address=form_data['address'],
        city=form_data['city'],
        pincode=form_data['pincode'],
        payment_method=form_data['payment_method'],
        coupon_code=summary['coupon'].code if summary['coupon'] else '',
        subtotal=summary['subtotal'],
        discount_amount=summary['coupon_discount'],
        total_amount=summary['total'],
        status=Order.STATUS_CONFIRMED,
    )

    for line in items:
        size_row = ProductSize.objects.select_for_update().get(
            product=line.product, size=line.size
        )
        size_row.stock -= line.quantity
        size_row.save(update_fields=['stock'])

        OrderItem.objects.create(
            order=order,
            product=line.product,
            product_name=line.product.name,
            brand_name=line.product.brand.name,
            size=line.size,
            quantity=line.quantity,
            price=line.unit_price,
        )

    cart_service.clear()
    return order
