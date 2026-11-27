from dataclasses import dataclass
from decimal import Decimal

from store.models import Coupon, Product, ProductSize


@dataclass
class CartLineItem:
    key: str
    product: Product
    size: str
    quantity: int
    unit_price: Decimal
    mrp_price: Decimal
    line_total: Decimal
    max_stock: int


class CartService:
    """Session-backed shopping cart with size, stock, and coupon support."""

    CART_SESSION_KEY = 'cart'
    COUPON_SESSION_KEY = 'coupon_code'

    def __init__(self, request):
        self.session = request.session
        raw_cart = self.session.get(self.CART_SESSION_KEY, {})
        self.cart: dict[str, int] = raw_cart if isinstance(raw_cart, dict) else {}

    def _save(self) -> None:
        self.session[self.CART_SESSION_KEY] = self.cart
        self.session.modified = True

    @staticmethod
    def make_key(product_id: int, size: str) -> str:
        return f'{product_id}:{size}'

    @staticmethod
    def parse_key(key: str) -> tuple[int | None, str]:
        if ':' in key:
            pid_str, size = key.split(':', 1)
        else:
            pid_str, size = key, ''
        try:
            return int(pid_str), size
        except (TypeError, ValueError):
            return None, ''

    def add(self, product: Product, size: str, quantity: int = 1) -> tuple[bool, str]:
        if quantity < 1:
            return False, 'Quantity must be at least 1.'

        size_obj = product.sizes.filter(size=size).first()
        if not size_obj:
            return False, 'Please select a valid shoe size.'
        if size_obj.stock < 1:
            return False, f'Size {size} is currently out of stock.'

        key = self.make_key(product.id, size_obj.size)
        current_qty = int(self.cart.get(key, 0))
        new_qty = current_qty + quantity

        if new_qty > size_obj.stock:
            return False, f'Only {size_obj.stock} pairs available in {size_obj.size}.'

        self.cart[key] = new_qty
        self._save()
        return True, f'Added {product.name} ({size_obj.size}) to your cart.'

    def update(self, key: str, quantity: int) -> tuple[bool, str]:
        if key not in self.cart:
            return False, 'Item not found in cart.'
        if quantity <= 0:
            self.remove(key)
            return True, 'Item removed from cart.'

        product_id, size = self.parse_key(key)
        size_obj = ProductSize.objects.filter(product_id=product_id, size=size).first()
        if not size_obj or size_obj.stock < 1:
            self.remove(key)
            return False, 'Selected size is no longer available and was removed.'

        if quantity > size_obj.stock:
            self.cart[key] = size_obj.stock
            self._save()
            return False, f'Adjusted quantity to max available stock ({size_obj.stock}).'

        self.cart[key] = quantity
        self._save()
        return True, 'Cart updated.'

    def remove(self, key: str) -> None:
        if key in self.cart:
            del self.cart[key]
            self._save()

    def clear(self) -> None:
        self.session[self.CART_SESSION_KEY] = {}
        self.session.pop(self.COUPON_SESSION_KEY, None)
        self.session.modified = True

    def apply_coupon(self, code: str) -> tuple[bool, str]:
        code = code.strip().upper()
        if not code:
            self.clear_coupon()
            return True, 'Promo code removed.'

        coupon = Coupon.objects.filter(code=code).first()
        if not coupon:
            return False, 'Invalid promo code.'

        summary = self.summary()
        ok, err = coupon.is_valid_for(summary['subtotal'])
        if not ok:
            return False, err

        self.session[self.COUPON_SESSION_KEY] = coupon.code
        self.session.modified = True
        return True, f'Promo code {coupon.code} ({coupon.discount_percent}% OFF) applied!'

    def clear_coupon(self) -> None:
        if self.COUPON_SESSION_KEY in self.session:
            del self.session[self.COUPON_SESSION_KEY]
            self.session.modified = True

    def item_count(self) -> int:
        total = 0
        for qty in self.cart.values():
            try:
                total += max(0, int(qty))
            except (TypeError, ValueError):
                continue
        return total

    def summary(self) -> dict:
        parsed_entries = []
        product_ids = set()
        for key, qty in self.cart.items():
            pid, size = self.parse_key(key)
            try:
                qty_int = int(qty)
            except (TypeError, ValueError):
                qty_int = 0
            if pid and qty_int > 0:
                parsed_entries.append((key, pid, size, qty_int))
                product_ids.add(pid)

        products_map = {
            p.id: p
            for p in Product.objects.filter(id__in=product_ids, is_active=True)
            .select_related('brand', 'category')
            .prefetch_related('sizes')
        }

        items: list[CartLineItem] = []
        subtotal = Decimal('0.00')
        mrp_total = Decimal('0.00')

        for key, pid, size, qty in parsed_entries:
            product = products_map.get(pid)
            if not product:
                continue
            size_obj = next((s for s in product.sizes.all() if s.size == size), None)
            if not size_obj:
                size_obj = next((s for s in product.sizes.all() if s.stock > 0), None)
                if not size_obj:
                    continue
                size = size_obj.size

            effective_qty = min(qty, size_obj.stock) if size_obj.stock > 0 else 0
            if effective_qty <= 0:
                continue

            mrp = product.mrp_price or product.price
            line_total = product.price * effective_qty
            subtotal += line_total
            mrp_total += mrp * effective_qty
            items.append(
                CartLineItem(
                    key=key,
                    product=product,
                    size=size,
                    quantity=effective_qty,
                    unit_price=product.price,
                    mrp_price=mrp,
                    line_total=line_total,
                    max_stock=size_obj.stock,
                )
            )

        product_savings = max(Decimal('0.00'), mrp_total - subtotal)

        coupon = None
        coupon_discount = Decimal('0.00')
        coupon_code = self.session.get(self.COUPON_SESSION_KEY, '')
        if coupon_code and subtotal > 0:
            candidate = Coupon.objects.filter(code=coupon_code).first()
            if candidate:
                ok, _ = candidate.is_valid_for(subtotal)
                if ok:
                    coupon = candidate
                    coupon_discount = (
                        subtotal * Decimal(candidate.discount_percent) / Decimal('100')
                    ).quantize(Decimal('0.01'))
                else:
                    self.clear_coupon()
            else:
                self.clear_coupon()

        total = max(Decimal('0.00'), subtotal - coupon_discount)

        return {
            'items': items,
            'item_count': sum(i.quantity for i in items),
            'subtotal': subtotal,
            'mrp_total': mrp_total,
            'product_savings': product_savings,
            'coupon': coupon,
            'coupon_discount': coupon_discount,
            'total': total,
        }
