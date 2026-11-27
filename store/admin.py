from decimal import Decimal

from django.contrib import admin
from django.utils.html import format_html

from .models import Brand, Category, Coupon, EmailOTP, Order, OrderItem, Product, ProductSize


class ProductSizeInline(admin.TabularInline):
    model = ProductSize
    extra = 4
    min_num = 1


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ('product', 'product_name', 'brand_name', 'size', 'quantity', 'price')
    can_delete = False


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'slug', 'display_order', 'product_count')
    list_editable = ('display_order',)
    prepopulated_fields = {'slug': ('name',)}
    search_fields = ('name',)

    @admin.display(description='Products')
    def product_count(self, obj):
        return obj.products.count()


@admin.register(Brand)
class BrandAdmin(admin.ModelAdmin):
    list_display = ('id', 'logo_preview', 'name', 'slug', 'is_featured', 'is_active', 'display_order', 'product_count')
    list_filter = ('is_featured', 'is_active')
    list_editable = ('is_featured', 'is_active', 'display_order')
    prepopulated_fields = {'slug': ('name',)}
    search_fields = ('name', 'tagline')

    @admin.display(description='Logo')
    def logo_preview(self, obj):
        if obj.image:
            return format_html('<img src="{}" style="height:36px;width:48px;object-fit:contain;border-radius:4px;" />', obj.image.url)
        return '-'

    @admin.display(description='Products')
    def product_count(self, obj):
        return obj.products.count()


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'image_preview',
        'name',
        'brand',
        'category',
        'price',
        'mrp_price',
        'discount_badge',
        'stock_summary',
        'is_featured',
        'is_active',
    )
    list_filter = ('brand', 'category', 'is_featured', 'is_active')
    list_editable = ('price', 'mrp_price', 'is_featured', 'is_active')
    search_fields = ('name', 'brand__name', 'category__name', 'colorway', 'offer_label')
    prepopulated_fields = {'slug': ('name',)}
    inlines = [ProductSizeInline]
    ordering = ('-id',)
    actions = ['apply_20_percent_offer', 'clear_offer', 'mark_featured', 'mark_active']

    @admin.display(description='Photo')
    def image_preview(self, obj):
        if obj.image:
            return format_html('<img src="{}" style="height:44px;width:44px;object-fit:cover;border-radius:6px;" />', obj.image.url)
        return '-'

    @admin.display(description='Offer')
    def discount_badge(self, obj):
        if obj.has_offer:
            return format_html('<span style="color:#dc2626;font-weight:600;">{}% OFF</span>', obj.discount_percent)
        return 'MRP'

    @admin.display(description='Stock')
    def stock_summary(self, obj):
        total = obj.total_stock
        color = '#16a34a' if total > 5 else ('#d97706' if total > 0 else '#dc2626')
        return format_html('<span style="color:{};font-weight:600;">{} units</span>', color, total)

    @admin.action(description='Apply 20%% OFF on selected shoes')
    def apply_20_percent_offer(self, request, queryset):
        for product in queryset:
            base = product.mrp_price or product.price
            product.mrp_price = base
            product.price = (base * Decimal('0.80')).quantize(Decimal('1'))
            if not product.offer_label:
                product.offer_label = 'Flat 20% Off'
            product.save()

    @admin.action(description='Clear offer (reset price to MRP)')
    def clear_offer(self, request, queryset):
        for product in queryset:
            if product.mrp_price:
                product.price = product.mrp_price
                product.offer_label = ''
                product.save()

    @admin.action(description='Mark selected shoes as Featured')
    def mark_featured(self, request, queryset):
        queryset.update(is_featured=True)

    @admin.action(description='Mark selected shoes as Active')
    def mark_active(self, request, queryset):
        queryset.update(is_active=True)


@admin.register(Coupon)
class CouponAdmin(admin.ModelAdmin):
    list_display = ('code', 'discount_percent', 'min_order_amount', 'is_active', 'valid_until')
    list_filter = ('is_active',)
    search_fields = ('code',)


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ('order_number', 'user', 'full_name', 'phone', 'total_amount', 'status', 'payment_method', 'created_at')
    list_filter = ('status', 'payment_method', 'created_at')
    list_editable = ('status',)
    search_fields = ('order_number', 'user__username', 'user__email', 'phone', 'full_name')
    readonly_fields = ('order_number', 'subtotal', 'discount_amount', 'total_amount', 'created_at')
    inlines = [OrderItemInline]


@admin.register(EmailOTP)
class EmailOTPAdmin(admin.ModelAdmin):
    list_display = ('email', 'purpose', 'attempts', 'is_used', 'created_at')
    list_filter = ('purpose', 'is_used')
    search_fields = ('email',)
