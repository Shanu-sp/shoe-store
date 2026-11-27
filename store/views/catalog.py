from decimal import Decimal, InvalidOperation

from django.core.paginator import Paginator
from django.db.models import Count, DecimalField, ExpressionWrapper, F, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string

from store.models import Brand, Category, Product, ProductSize

CATALOG_PAGE_SIZE = 9


def _filtered_catalog_context(request, base_qs, page_title: str, page_subtitle: str = ''):
    """Apply brand, category, size, offer, price, search, and sort filters uniformly."""
    qs = base_qs.filter(is_active=True).select_related('brand', 'category').prefetch_related('sizes')

    brand_slug = request.GET.get('brand', '').strip()
    category_slug = request.GET.get('category', '').strip()
    size_filter = request.GET.get('size', '').strip()
    offers_only = request.GET.get('offers', '').strip() == '1'
    min_price = request.GET.get('min_price', '').strip()
    max_price = request.GET.get('max_price', '').strip()
    sort_by = request.GET.get('sort', 'featured').strip()
    query = request.GET.get('q', '').strip()

    if brand_slug:
        qs = qs.filter(brand__slug__iexact=brand_slug)
    if category_slug:
        qs = qs.filter(category__slug__iexact=category_slug)
    if size_filter:
        qs = qs.filter(sizes__size=size_filter, sizes__stock__gt=0).distinct()
    if offers_only:
        qs = qs.filter(mrp_price__gt=F('price'))
    if query:
        qs = qs.filter(
            Q(name__icontains=query)
            | Q(brand__name__icontains=query)
            | Q(category__name__icontains=query)
            | Q(description__icontains=query)
            | Q(colorway__icontains=query)
        )

    for param, lookup in [(min_price, 'price__gte'), (max_price, 'price__lte')]:
        if param:
            try:
                qs = qs.filter(**{lookup: Decimal(param)})
            except InvalidOperation:
                pass

    if sort_by == 'price_asc':
        qs = qs.order_by('price', '-id')
    elif sort_by == 'price_desc':
        qs = qs.order_by('-price', '-id')
    elif sort_by == 'discount':
        qs = qs.annotate(
            savings_val=ExpressionWrapper(
                F('mrp_price') - F('price'), output_field=DecimalField(max_digits=10, decimal_places=2)
            )
        ).order_by('-savings_val', '-id')
    elif sort_by == 'newest':
        qs = qs.order_by('-created_at', '-id')
    else:
        qs = qs.order_by('-is_featured', '-created_at', '-id')

    paginator = Paginator(qs, CATALOG_PAGE_SIZE)
    page_obj = paginator.get_page(request.GET.get('page'))
    shown_count = page_obj.end_index() if paginator.count else 0
    progress_percent = int(round((shown_count / paginator.count) * 100)) if paginator.count else 0

    available_sizes = (
        ProductSize.objects.filter(stock__gt=0)
        .values_list('size', flat=True)
        .distinct()
        .order_by('size')
    )

    return {
        'page_title': page_title,
        'page_subtitle': page_subtitle,
        'products': page_obj,
        'page_obj': page_obj,
        'shown_count': shown_count,
        'progress_percent': progress_percent,
        'total_results': paginator.count,
        'all_brands': Brand.objects.filter(is_active=True),
        'all_categories': Category.objects.all(),
        'available_sizes': available_sizes,
        'active_filters': {
            'brand': brand_slug,
            'category': category_slug,
            'size': size_filter,
            'offers': offers_only,
            'min_price': min_price,
            'max_price': max_price,
            'sort': sort_by,
            'q': query,
        },
    }


def _render_catalog_response(request, ctx: dict):
    """Return partial JSON payload for Load More requests or full HTML page."""
    if request.GET.get('partial') == '1':
        page_obj = ctx['page_obj']
        html = render_to_string(
            'store/partials/_product_grid_items.html',
            {'products': page_obj},
            request=request,
        )
        return JsonResponse(
            {
                'html': html,
                'has_next': page_obj.has_next(),
                'next_page': page_obj.next_page_number() if page_obj.has_next() else None,
                'shown_count': ctx['shown_count'],
                'total_results': ctx['total_results'],
                'progress_percent': ctx['progress_percent'],
            }
        )
    return render(request, 'store/catalog/product_list.html', ctx)


def home(request):
    brands = (
        Brand.objects.filter(is_active=True)
        .annotate(active_count=Count('products', filter=Q(products__is_active=True)))
        .order_by('display_order', 'name')
    )
    categories = (
        Category.objects.annotate(
            active_count=Count('products', filter=Q(products__is_active=True))
        ).order_by('display_order', 'name')
    )
    offer_products = (
        Product.objects.filter(is_active=True, mrp_price__gt=F('price'))
        .select_related('brand', 'category')
        .prefetch_related('sizes')
        .order_by('-is_featured', '-created_at')[:8]
    )
    featured_products = (
        Product.objects.filter(is_active=True)
        .select_related('brand', 'category')
        .prefetch_related('sizes')
        .order_by('-is_featured', '-created_at')[:8]
    )
    hero_spotlight = list(offer_products[:4]) or list(featured_products[:4])
    total_product_count = Product.objects.filter(is_active=True).count()
    return render(
        request,
        'store/catalog/home.html',
        {
            'brands': brands,
            'categories': categories,
            'offer_products': offer_products,
            'featured_products': featured_products,
            'hero_spotlight': hero_spotlight,
            'total_product_count': total_product_count,
        },
    )


def product_list(request):
    ctx = _filtered_catalog_context(
        request,
        Product.objects.all(),
        page_title='All Branded Shoes',
        page_subtitle='Explore authentic Men, Women & Kids footwear with exclusive deals.',
    )
    return _render_catalog_response(request, ctx)


def category_products(request, slug):
    category = get_object_or_404(Category, slug=slug)
    ctx = _filtered_catalog_context(
        request,
        Product.objects.filter(category=category),
        page_title=f"{category.name}'s Shoes",
        page_subtitle=category.description or f'Curated branded footwear for {category.name}.',
    )
    ctx['current_category'] = category
    return _render_catalog_response(request, ctx)


def brand_products(request, slug):
    brand = get_object_or_404(Brand, slug=slug, is_active=True)
    ctx = _filtered_catalog_context(
        request,
        Product.objects.filter(brand=brand),
        page_title=f'{brand.name} Footwear',
        page_subtitle=brand.tagline or f'Shop official {brand.name} shoes for Men, Women & Kids.',
    )
    ctx['current_brand'] = brand
    return _render_catalog_response(request, ctx)


def brand_products_by_id(request, brand_id):
    brand = get_object_or_404(Brand, id=brand_id, is_active=True)
    return redirect('store:brand_products', slug=brand.slug, permanent=True)


def collection(request, brand, category):
    brand_obj = get_object_or_404(Brand, slug__iexact=brand, is_active=True)
    category_obj = get_object_or_404(Category, slug__iexact=category)
    ctx = _filtered_catalog_context(
        request,
        Product.objects.filter(brand=brand_obj, category=category_obj),
        page_title=f'{brand_obj.name} — {category_obj.name}',
        page_subtitle=f'Branded {category_obj.name.lower()} shoes from {brand_obj.name}.',
    )
    ctx['current_brand'] = brand_obj
    ctx['current_category'] = category_obj
    return _render_catalog_response(request, ctx)


def offers_list(request):
    ctx = _filtered_catalog_context(
        request,
        Product.objects.filter(mrp_price__gt=F('price')),
        page_title='Hot Deals & Branded Offers',
        page_subtitle='Limited-time price drops on Men, Women & Kids sneakers.',
    )
    return _render_catalog_response(request, ctx)


def search(request):
    query = request.GET.get('q', '').strip()
    base_qs = Product.objects.all() if query else Product.objects.none()
    ctx = _filtered_catalog_context(
        request,
        base_qs,
        page_title=f'Search: "{query}"' if query else 'Search Shoes',
        page_subtitle='Showing matching branded footwear.',
    )
    ctx['query'] = query
    return _render_catalog_response(request, ctx)


def product_detail(request, slug):
    product = get_object_or_404(
        Product.objects.select_related('brand', 'category').prefetch_related('sizes'),
        slug=slug,
        is_active=True,
    )
    related_products = (
        Product.objects.filter(is_active=True)
        .filter(Q(category=product.category) | Q(brand=product.brand))
        .exclude(pk=product.pk)
        .select_related('brand', 'category')
        .prefetch_related('sizes')[:4]
    )
    return render(
        request,
        'store/catalog/product_detail.html',
        {
            'product': product,
            'sizes': product.sizes.all(),
            'related_products': related_products,
        },
    )


def product_detail_by_id(request, pk):
    product = get_object_or_404(Product, pk=pk, is_active=True)
    return redirect('store:detail', slug=product.slug, permanent=True)
