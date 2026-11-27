from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils.text import slugify

from store.models import Brand, Category, Coupon, Product, ProductSize


class Command(BaseCommand):
    help = 'Seed brands, categories, offers, coupons, and KB-sized shoe products idempotently.'

    def handle(self, *args, **options):
        media_root = Path(settings.MEDIA_ROOT)

        def pick_image(preferred: str, fallback: str) -> str:
            if (media_root / preferred).exists():
                return preferred
            return fallback

        # 1. Categories (Men, Women, Kids) with real shoe category thumbnails
        categories_data = [
            (
                'Men',
                'men',
                1,
                'Running, lifestyle & court sneakers engineered for men.',
                pick_image('products/airforce.webp', ''),
            ),
            (
                'Women',
                'women',
                2,
                'Lightweight, everyday and performance footwear for women.',
                pick_image('products/breknet.webp', ''),
            ),
            (
                'Kids',
                'kids',
                3,
                'Durable, playful sneakers built for active kids.',
                pick_image('products/palmero_kids.webp', ''),
            ),
        ]

        cat_map = {}
        for name, slug, order, desc, img in categories_data:
            cat, _ = Category.objects.update_or_create(
                slug=slug,
                defaults={
                    'name': name,
                    'display_order': order,
                    'description': desc,
                    'image': img or None,
                },
            )
            cat_map[slug] = cat

        # 2. Brands (existing 3 + 3 new brands)
        brands_data = [
            ('Nike', 'nike', 'brands/nikebr.jpg', 'Just Do It — Iconic Air & Running Tech', 1),
            ('Adidas', 'adidas', 'brands/ad4.jpg', 'Originals, Samba & Cloudfoam Performance', 2),
            ('Puma', 'puma', 'brands/puma-logo_3orj6a0.jpg', 'Forever Faster — Motorsport & Suede Icons', 3),
            ('New Balance', 'new-balance', 'brands/new_balance.webp', 'Fearlessly Independent — Cushioning & Retro Runners', 4),
            ('Reebok', 'reebok', 'brands/reebok.webp', 'Heritage Classics & Everyday Training', 5),
            ('Vans', 'vans', 'brands/vans.webp', 'Off The Wall — Skate & Street Classics', 6),
        ]

        brand_map = {}
        for name, slug, img, tagline, order in brands_data:
            brand, _ = Brand.objects.update_or_create(
                slug=slug,
                defaults={
                    'name': name,
                    'image': pick_image(img, 'brands/nikebr.jpg'),
                    'tagline': tagline,
                    'display_order': order,
                    'is_featured': True,
                    'is_active': True,
                },
            )
            brand_map[slug] = brand

        # 3. Curated Products across Men, Women, Kids & all 6 brands (with realistic offers)
        products_catalog = [
            # Adidas
            ('Adidas Superstar II', 'adidas', 'men', 'products/3387deadbc384c9093cb86a2dab4f21f_yvW1gNK.webp', 8499, 10999, 'Flat 23% Off', 'Cloud White / Core Black', 'Full-Grain Leather', True, 'Iconic shell-toe street sneaker with serrated 3-Stripes and cushioned cupsole.'),
            ('Adidas Superstar ADV Black', 'adidas', 'men', 'products/ADIDAS_SUPERSTAR_ADV_BLACK_WHITE_SHOES_800x.webp', 7999, 9999, 'Hot Deal', 'Core Black / White', 'Premium Leather', True, 'Reinforced skate-ready edition of the classic Superstar in stealth black.'),
            ('Adidas Rapidfit Cloudfoam', 'adidas', 'men', 'products/shopping.webp', 4199, 5999, '30% Off', 'Halo White / Grey', 'Breathable Mesh', True, 'Featherlight Cloudfoam midsole built for all-day walking and gym sessions.'),
            ('Adidas Breaknet Sleek', 'adidas', 'women', 'products/breknet.webp', 3999, 4999, 'Season Deal', 'Off White / Rose', 'Synthetic Suede', True, 'Clean court-inspired low-top silhouette tailored for effortless daily wear.'),
            ('Adidas Marvel Spiderman', 'adidas', 'kids', 'products/spiderman.webp', 3199, 3999, 'Kids Special', 'Red / Royal Blue', 'Mesh & Strap', True, 'Fun Marvel Spider-Man graphics paired with kid-friendly grip and soft cushioning.'),

            # Nike
            ('Nike Air Force', 'nike', 'men', 'products/airforce.webp', 7499, 9695, 'Bestseller Deal', 'Triple White', 'Tumbled Leather', True, 'The timeless hoops legend featuring Air-Sole cushioning and crisp leather overlays.'),
            ('Nike Vomero Plus ZoomX', 'nike', 'men', 'products/NIKEVOMEROPLUS.avif', 11499, 14995, 'Runner Offer', 'Crimson / Black', 'Engineered Mesh', True, 'Max-cushion ZoomX foam runner designed for high-mileage road comfort.'),
            ('Nike Revolution 7', 'nike', 'men', 'products/OPAC.jpeg', 3299, 4295, 'Value Drop', 'Black / White', 'Knit Textile', False, 'Soft foam ride and durable traction pattern for everyday road running.'),
            ('Nike Pegasus', 'nike', 'women', 'products/afb69fd0_fb0f_4f8c_a30f_5fdfae4f03b1_gYnH6GE.jpg', 4999, 6495, '23% Off', 'White / Platinum', 'Flymesh Upper', True, 'Responsive daily trainer balancing lightweight breathability with snappy heel bounce.'),
            ('Nike Quest 6 Crimson', 'nike', 'women', 'products/OIP.webp', 4499, 5995, '25% Off', 'White / Bright Crimson', 'Mesh & Foam', False, 'Supportive midfoot fit band and plush ride crafted for women runners.'),
            ('Nike Court Borough', 'nike', 'kids', 'products/courtb.webp', 3299, 3999, 'Kids Offer', 'White / Navy', 'Synthetic Leather', True, 'All-star court classic redesigned with easy flex grooves for growing feet.'),

            # Puma
            ('Puma Speedcat', 'puma', 'men', 'products/speedcat.webp', 6999, 8999, 'Motorsport Drop', 'Puma Black / White', 'Soft Suede', True, 'F1-inspired low-profile racing silhouette crafted in velvety suede.'),
            ('Puma Velocity Nitro', 'puma', 'men', 'products/310471_15_sv01.jpg', 7999, 10999, '27% Off', 'White / Mint Nitro', 'Mono-Mesh', True, 'Nitrogen-infused NITRO foam runner delivering explosive energy return.'),
            ('Puma Palermo Gum', 'puma', 'women', 'products/9_704bf82f-b250-4965-bd0c-949706a5ba0f.webp', 5499, 6999, '21% Off', 'Warm Cream / Gum', 'Suede & Leather', True, '80s terrace classic featuring a signature T-toe overlay and gum rubber sole.'),
            ('Puma Suede Stead Edition', 'puma', 'women', 'products/Charles-F.-Stead-x-PUMA-Suede-5.webp', 5999, 7999, 'Limited Offer', 'Burnt Orange / Cream', 'Charles F. Stead Suede', False, 'Heritage Puma Suede dressed in rich English suede with contrast formstrip.'),
            ('Puma Youth Suede Palermo', 'puma', 'kids', 'products/palmero_kids.webp', 4499, 5999, '25% Off', 'Pink / Cream Gum', 'Soft Suede', True, 'Scaled-down Palermo street icon made comfy for juniors.'),
            ('Puma Howzat Spike Junior', 'puma', 'kids', 'products/howzat-spike-junior-20-shoes.avif', 2999, 3999, 'Junior Sports', 'White / Navy', 'Synthetic Mesh', False, 'Lightweight junior turf & cricket trainer with high-grip outsole.'),
            ('Puma Future Pro FG', 'puma', 'men', 'products/AG-Football-Shoes.avif', 5199, 6999, '26% Off', 'Black / White', 'FuzionFit Knit', False, 'Multi-stud football boots built for agility on firm natural and artificial turf.'),

            # New Balance (New Brand)
            ('New Balance 2002R Protection', 'new-balance', 'men', 'products/nb_2002r.webp', 9999, 12999, '23% Off', 'Steel Grey', 'Suede & Mesh', True, '2000s-inspired performance runner upgraded with ABZORB & N-ergy heel cushioning.'),
            ('New Balance 574 Core', 'new-balance', 'kids', 'products/nb_classic.webp', 4199, 5499, 'Kids Deal', 'Classic Navy / Grey', 'Suede / Textile', False, 'Everyday ENCAP-cushioned heritage sneaker sized for active youth.'),
            ('New Balance 327 Lifestyle', 'new-balance', 'women', 'products/nb_women.webp', 6799, 8999, '24% Off', 'Cream / Slate', 'Nylon & Suede', True, '70s heritage wedge profile with oversized N branding and lugged outsole.'),

            # Reebok (New Brand)
            ('Reebok Freestyle Hi', 'reebok', 'women', 'products/reebok_freestyle.webp', 5299, 6999, '24% Off', 'Chalk White', 'Soft Garment Leather', True, 'Iconic 80s ankle-strap aerobics sneaker rebuilt with plush EVA cushioning.'),
            ('Reebok Classic Hi Black', 'reebok', 'men', 'products/reebok_high_black.webp', 5499, 7499, '27% Off', 'Jet Black', 'Full-Grain Leather', False, 'High-top retro silhouette with dual ankle straps and high-abrasion rubber sole.'),

            # Vans (New Brand)
            ('Vans Old Skool Classic', 'vans', 'men', 'products/vans_classic.webp', 4499, 5999, '25% Off', 'Black / White', 'Canvas & Suede', True, 'The original sidestripe skate shoe with reinforced toe caps and waffle outsole.'),
            ('Vans Sk8-Low Street', 'vans', 'women', 'products/vans_skate_07.webp', 4299, 5499, '22% Off', 'Charcoal / Cream', 'Heavy Canvas', False, 'Low-cut skate classic with padded collars for daily comfort.'),
            ('Vans Asher Junior Slip-On', 'vans', 'kids', 'products/vans_kids_03.webp', 2499, 3299, 'Kids Deal', 'Checkerboard Black', 'Breathable Canvas', True, 'Easy slip-on kids sneaker with elastic side accents and signature waffle grip.'),

            # Additional Men / Women / Kids drops so every category & Offers tests Load More (> 9 items)
            ('Nike SB Dunk Low Pro', 'nike', 'men', 'products/nike_extra_1.webp', 8999, 10795, '17% Off', 'Black / Fog Gum', 'Suede Upper', True, 'Iconic skate-tuned Dunk Low featuring Zoom Air heel unit and grippy gum sole.'),
            ('Nike SB Dunk Low Junior', 'nike', 'kids', 'products/nike_extra_2.webp', 5499, 6995, 'Kids Drop', 'Black / Wolf Grey', 'Durable Suede', False, 'Scaled-down SB Dunk with cushioned collar and classic skate grip.'),
            ('Nike Air Force WMNS', 'nike', 'women', 'products/airforce.webp', 7699, 9695, '21% Off', 'Pure White', 'Smooth Leather', False, 'Classic Air Force 1 low silhouette crafted for everyday street styling.'),
            ('Nike Court Borough Low Recraft', 'nike', 'kids', 'products/OPAC.jpeg', 3499, 4495, '22% Off', 'Black / White', 'Synthetic Leather', False, 'Redesigned toe box and midfoot give active kids extra room to move.'),

            ('Adidas Grand Court Cloudfoam', 'adidas', 'women', 'products/shopping.webp', 4299, 5999, '28% Off', 'Cloud White', 'Recycled Mesh', False, 'Plush Cloudfoam Comfort sockliner paired with crisp clean court lines.'),
            ('Adidas Superstar Junior Shell', 'adidas', 'kids', 'products/ADIDAS_SUPERSTAR_ADV_BLACK_WHITE_SHOES_800x.webp', 4999, 6499, '23% Off', 'Core Black / White', 'Leather Upper', False, 'Iconic rubber shell toe built tough for school and weekend play.'),

            ('Puma Palermo Sand', 'puma', 'men', 'products/palmero.webp', 5799, 6999, '17% Off', 'Warm Sand / White', 'Soft Suede', False, 'Retro terrace styling in warm sand suede with signature gum rubber outsole.'),
            ('Puma Speedcat Junior', 'puma', 'kids', 'products/speedcat.webp', 4299, 5499, 'Kids Offer', 'Black / White', 'Soft Suede', False, 'Junior edition of the low-profile motorsport icon.'),

            ('New Balance 574 Classic', 'new-balance', 'men', 'products/nb_extra_1.webp', 7499, 9499, '21% Off', 'Team Navy / Grey', 'Suede & Mesh', True, 'Timeless 574 runner blending ENCAP midsole support with breathable suede.'),
            ('Reebok Classic Freestyle Junior', 'reebok', 'kids', 'products/reebok_freestyle.webp', 3599, 4599, '22% Off', 'Chalk White', 'Soft Leather', False, 'Supportive high-top straps and lightweight EVA cushion for juniors.'),
        ]

        men_sizes = ['UK 6', 'UK 7', 'UK 8', 'UK 9', 'UK 10', 'UK 11']
        women_sizes = ['UK 4', 'UK 5', 'UK 6', 'UK 7', 'UK 8']
        kids_sizes = ['UK 2K', 'UK 3K', 'UK 4K', 'UK 5K', 'UK 6K']

        for (
            name,
            brand_slug,
            cat_slug,
            img_path,
            price,
            mrp,
            offer_label,
            colorway,
            material,
            featured,
            desc,
        ) in products_catalog:
            brand = brand_map[brand_slug]
            cat = cat_map[cat_slug]
            safe_img = pick_image(img_path, 'products/airforce.webp')

            product = Product.objects.filter(name__iexact=name, brand=brand).first()
            if product:
                product.category = cat
                product.price = Decimal(price)
                product.mrp_price = Decimal(mrp)
                product.offer_label = offer_label
                product.colorway = colorway
                product.material = material
                product.description = desc
                product.image = safe_img
                product.is_featured = featured
                product.is_active = True
                product.save()
            else:
                slug_base = slugify(f'{brand.name}-{name}')[:140]
                product = Product.objects.create(
                    name=name,
                    slug=slug_base,
                    brand=brand,
                    category=cat,
                    price=Decimal(price),
                    mrp_price=Decimal(mrp),
                    offer_label=offer_label,
                    colorway=colorway,
                    material=material,
                    description=desc,
                    image=safe_img,
                    is_featured=featured,
                    is_active=True,
                )

            target_sizes = kids_sizes if cat_slug == 'kids' else (women_sizes if cat_slug == 'women' else men_sizes)
            for idx, sz in enumerate(target_sizes):
                ProductSize.objects.get_or_create(
                    product=product,
                    size=sz,
                    defaults={'stock': 14 if idx % 2 == 0 else 8},
                )

        # 4. Active Storefront Promo Coupons
        Coupon.objects.update_or_create(
            code='SHOE10',
            defaults={
                'discount_percent': 10,
                'min_order_amount': Decimal('1999.00'),
                'is_active': True,
            },
        )
        Coupon.objects.update_or_create(
            code='SAVE15',
            defaults={
                'discount_percent': 15,
                'min_order_amount': Decimal('6999.00'),
                'is_active': True,
            },
        )

        self.stdout.write(
            self.style.SUCCESS(
                f'Seed complete: {Brand.objects.count()} brands, '
                f'{Category.objects.count()} categories, '
                f'{Product.objects.count()} products, '
                f'{Coupon.objects.count()} coupons.'
            )
        )
