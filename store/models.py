from decimal import Decimal
import uuid

from django.contrib.auth.models import User
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone
from django.utils.text import slugify


def _unique_slug(instance, value: str, max_length: int) -> str:
    """Generate a unique slug for model instances."""
    base = slugify(value) or 'item'
    base = base[:max_length]
    slug = base
    model_cls = instance.__class__
    counter = 1
    while model_cls.objects.filter(slug=slug).exclude(pk=instance.pk).exists():
        suffix = f'-{counter}'
        slug = f"{base[:max_length - len(suffix)]}{suffix}"
        counter += 1
    return slug


class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True, blank=True)
    description = models.TextField(blank=True)
    image = models.ImageField(upload_to='categories/', blank=True, null=True)
    display_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ['display_order', 'name']
        verbose_name_plural = 'Categories'

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = _unique_slug(self, self.name, 120)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class Brand(models.Model):
    name = models.CharField(max_length=80, unique=True)
    slug = models.SlugField(max_length=100, unique=True, blank=True)
    image = models.ImageField(upload_to='brands/')
    tagline = models.CharField(max_length=160, blank=True)
    is_featured = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)
    display_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ['display_order', 'name']

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = _unique_slug(self, self.name, 100)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class Product(models.Model):
    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=140, unique=True, blank=True)
    brand = models.ForeignKey(Brand, on_delete=models.CASCADE, related_name='products')
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name='products')
    price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        help_text='Current selling price (offer price).',
    )
    mrp_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        help_text='Original MRP before discount. Set higher than price to show an offer badge.',
    )
    offer_label = models.CharField(max_length=50, blank=True, help_text='Optional badge e.g. Hot Deal')
    colorway = models.CharField(max_length=80, blank=True)
    material = models.CharField(max_length=80, blank=True)
    description = models.TextField()
    image = models.ImageField(upload_to='products/')
    is_featured = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['-created_at', '-id']

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = _unique_slug(self, f'{self.brand.name}-{self.name}', 140)
        if self.mrp_price is None or self.mrp_price < self.price:
            self.mrp_price = self.price
        super().save(*args, **kwargs)

    @property
    def has_offer(self) -> bool:
        return bool(self.mrp_price and self.mrp_price > self.price)

    @property
    def discount_percent(self) -> int:
        if not self.has_offer:
            return 0
        return int(round(((self.mrp_price - self.price) / self.mrp_price) * 100))

    @property
    def savings(self) -> Decimal:
        if not self.has_offer:
            return Decimal('0.00')
        return self.mrp_price - self.price

    @property
    def total_stock(self) -> int:
        # Uses prefetched sizes when available to avoid extra queries
        return sum(s.stock for s in self.sizes.all())

    @property
    def in_stock(self) -> bool:
        return self.total_stock > 0

    def __str__(self):
        return f'{self.brand.name} {self.name}'


class ProductSize(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='sizes')
    size = models.CharField(max_length=16)
    stock = models.PositiveIntegerField(default=10)

    class Meta:
        unique_together = ('product', 'size')
        ordering = ['id']

    def __str__(self):
        return f'{self.product.name} ({self.size}: {self.stock})'


class Coupon(models.Model):
    code = models.CharField(max_length=32, unique=True)
    discount_percent = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(75)]
    )
    min_order_amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    is_active = models.BooleanField(default=True)
    valid_until = models.DateTimeField(null=True, blank=True)

    def save(self, *args, **kwargs):
        self.code = self.code.strip().upper()
        super().save(*args, **kwargs)

    def is_valid_for(self, subtotal: Decimal) -> tuple[bool, str]:
        if not self.is_active:
            return False, 'This promo code is no longer active.'
        if self.valid_until and timezone.now() > self.valid_until:
            return False, 'This promo code has expired.'
        if subtotal < self.min_order_amount:
            return False, f'Minimum order of ₹{self.min_order_amount:.0f} required for {self.code}.'
        return True, ''

    def __str__(self):
        return f'{self.code} ({self.discount_percent}% OFF)'


class EmailOTP(models.Model):
    PURPOSE_SIGNUP = 'signup'
    PURPOSE_RESET = 'reset'
    PURPOSE_CHOICES = [
        (PURPOSE_SIGNUP, 'Signup Verification'),
        (PURPOSE_RESET, 'Password Reset'),
    ]

    email = models.EmailField(db_index=True)
    purpose = models.CharField(max_length=20, choices=PURPOSE_CHOICES, default=PURPOSE_SIGNUP)
    otp = models.CharField(max_length=6)
    attempts = models.PositiveSmallIntegerField(default=0)
    is_used = models.BooleanField(default=False)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        unique_together = ('email', 'purpose')

    def is_expired(self, minutes: int = 5) -> bool:
        return (timezone.now() - self.created_at).total_seconds() > minutes * 60

    def __str__(self):
        return f'{self.email} [{self.purpose}]'


class Order(models.Model):
    STATUS_PENDING = 'pending'
    STATUS_CONFIRMED = 'confirmed'
    STATUS_PACKED = 'packed'
    STATUS_SHIPPED = 'shipped'
    STATUS_DELIVERED = 'delivered'
    STATUS_CANCELLED = 'cancelled'

    STATUS_CHOICES = [
        (STATUS_PENDING, 'Pending'),
        (STATUS_CONFIRMED, 'Confirmed'),
        (STATUS_PACKED, 'Packed'),
        (STATUS_SHIPPED, 'Shipped'),
        (STATUS_DELIVERED, 'Delivered'),
        (STATUS_CANCELLED, 'Cancelled'),
    ]

    PAYMENT_COD = 'cod'
    PAYMENT_CHOICES = [
        (PAYMENT_COD, 'Cash on Delivery'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='orders')
    order_number = models.CharField(max_length=24, unique=True, blank=True)
    full_name = models.CharField(max_length=120, blank=True)
    address = models.TextField(blank=True, null=True)
    city = models.CharField(max_length=80, blank=True)
    pincode = models.CharField(max_length=12, blank=True)
    phone = models.CharField(max_length=15, blank=True, null=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_CONFIRMED)
    payment_method = models.CharField(max_length=20, choices=PAYMENT_CHOICES, default=PAYMENT_COD)
    coupon_code = models.CharField(max_length=32, blank=True)
    subtotal = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    discount_amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    total_amount = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['-created_at', '-id']

    def save(self, *args, **kwargs):
        if not self.order_number:
            self.order_number = f"ORD-{timezone.now():%Y%m%d}-{uuid.uuid4().hex[:6].upper()}"
        super().save(*args, **kwargs)

    def __str__(self):
        return self.order_number or f'Order #{self.id}'


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.PROTECT, null=True, blank=True)
    product_name = models.CharField(max_length=120, blank=True)
    brand_name = models.CharField(max_length=80, blank=True)
    size = models.CharField(max_length=16, blank=True)
    quantity = models.PositiveIntegerField()
    price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)

    @property
    def line_total(self) -> Decimal:
        return (self.price or Decimal('0.00')) * self.quantity

    def __str__(self):
        label = self.product_name or (self.product.name if self.product else 'Item')
        size_part = f' ({self.size})' if self.size else ''
        return f'{label}{size_part} x {self.quantity}'
