# ShoeStore — Expert Architecture, Audit & Enhancement Plan

> **Stack Lock**: Python 3.12 · Django 6.0.3 · SQLite (dev) · Django Templates · Bootstrap 5.3 · Vanilla CSS & JS · `django-allauth` · Pillow
> **Scope**: Full audit of current codebase, bug & security remediation, UI/UX redesign blueprint, clean Modular MVT architecture, Admin Panel upgrade, KB-only image catalog expansion (Men, Women, Kids + Branded Offers), and verification checklist.

---

## 1. Executive Assessment

Your current repository demonstrates working end-to-end Django fundamentals: brand/category filtering, session cart, OTP email verification, `django-allauth` hooks, and order persistence. However, as an organic manual build, it currently suffers from **structural duplication, critical runtime/security bugs, broken HTML/CSS layouts, and missing core e-commerce domain features** (shoe sizes, inventory stock, offers/discounts, cart quantity/removal, and order detail tracking).

**Good news**: You do **not** need to change your tech stack. Django 6 + MVT + Bootstrap 5 + Vanilla CSS/JS can deliver a fast, crisp, production-grade sneaker storefront once refactored into clean modular layers.

### Structural Consolidation Completed
- Previously, the workspace contained **two diverging copies**: root (`store/`, `shoes_store/`) and a nested git repo (`shoe-store/`) which held the only `db.sqlite3` (`3` brands, `3` categories, `8` products, `1` superuser) and newer `ForeignKey` model/template updates.
- All active database records, media files, static assets, models, views, templates, and migrations have been consolidated into the canonical project root before removing the nested `shoe-store/` duplicate.

---

## 2. Complete Bug & Gap Registry (Audited Line-by-Line)

### 2.1 Critical Security & Data Integrity Issues

| ID | Severity | Location | Issue & Risk | Required Fix |
|---|---|---|---|---|
| **SEC-1** | **CRITICAL** | `shoes_store/settings.py` | Live `SECRET_KEY` and **Gmail SMTP credentials (`EMAIL_HOST_USER` & `EMAIL_HOST_PASSWORD`)** are hardcoded in source control. | Rotate the Gmail app password immediately. Load `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`, and email credentials via `.env` / environment variables (`os.environ`). |
| **SEC-2** | **CRITICAL** | `store/views.py` (`signup`) | Plaintext user password is stored in session (`request.session['signup_password'] = password`) while waiting for OTP verification. | Create inactive user (`is_active=False`) with Django's hashed `create_user(...)` immediately, or store only a signed token/hashed password—never raw plaintext in session. |
| **SEC-3** | **HIGH** | `store/models.py` (`EmailOTP`) & `store/views.py` | 1) `EmailOTP.created_at` uses `auto_now_add=True`, so `update_or_create()` in `forgot_password` & `resend_otp` **does not refresh `created_at`**—a resent OTP can be expired immediately.<br>2) `signup` uses `.create()` instead of `update_or_create()`, leaving stale OTP rows.<br>3) `resend_otp` uses a hardcoded different sender email (`shanualr20@gmail.com`) than `signup` (`shanusp17@gmail.com`).<br>4) No attempt-count lockout or `purpose` field (`signup` vs `reset`). | Add `purpose`, `updated_at`/`created_at` explicitly refreshed on resend, single-use invalidation, max verification attempts (e.g., 5), and centralize email sending via `settings.DEFAULT_FROM_EMAIL` inside `store/services/otp.py`. |
| **SEC-4** | **HIGH** | `store/views.py` (`reset_password`, `verify_login_otp`) | `User.objects.get(email=email)` crashes with `MultipleObjectsReturned` if two accounts share an email (`auth_user.email` is not unique by default). | Enforce unique normalized email on signup/account creation and query safely via `.filter(email__iexact=email).first()`. |
| **SEC-5** | **HIGH** | `store/views.py` (`logout_view`) | Logs user out via `GET` request (CSRF logout vulnerability). | Require `POST` (`@require_POST`) with `{% csrf_token %}` on navbar & profile logout buttons. |
| **SEC-6** | **MEDIUM** | `store/models.py` (`OrderItem`) | `product = ForeignKey(Product, on_delete=models.CASCADE)`—deleting a discontinued product in Admin silently erases historical customer order items. | Use `on_delete=models.PROTECT` (or `SET_NULL`) and snapshot `product_name`, `brand_name`, `size`, and `unit_price` on `OrderItem`. |
| **SEC-7** | **MEDIUM** | `shoes_store/settings.py` & `db.sqlite3` | `django-allauth` Google login button exists in `login.html`, yet `django_site` is `example.com` and `socialaccount_socialapp` is empty (`[]`), plus `registration/login.html` is a leftover duplicate template. | Configure `django_site` properly, gate Google OAuth button dynamically on configured `SocialApp` (or configure env-based `SOCIALACCOUNT_PROVIDERS`), and remove dead `registration/login.html`. |

---

### 2.2 Functional & Runtime Bugs

| ID | Severity | Location | Bug Description | Fix |
|---|---|---|---|---|
| **BUG-1** | **CRITICAL** | `store/views.py` (`search`) | `Q(brand__icontains=query)` **crashes with `FieldError`** against `ForeignKey(Brand)` whenever a user searches. | Query `Q(name__icontains=q) \| Q(brand__name__icontains=q) \| Q(category__name__icontains=q) \| Q(description__icontains=q)` with `.select_related('brand', 'category')`. |
| **BUG-2** | **CRITICAL** | `store/views.py` (`place_order`) & `detail.html` | **"Buy Now" button** links to `{% url 'order' %}` (`place_order`), which **wipes the user's cart (`request.session['cart'] = {}`) without saving an `Order` or asking for an address**. | Implement a real Buy Now flow (adds selected product + size to cart/session checkout and redirects to `checkout`), and remove the fake `place_order` view & `order.html`. |
| **BUG-3** | **HIGH** | `store/views.py` (`add_to_cart`, `cart_view`, `checkout`) | 1) No validation on `quantity`: submitting `-5` creates a negative cart total.<br>2) No **update quantity** or **remove item** actions.<br>3) `checkout` allows placing an **empty cart** order of `₹0`.<br>4) Not wrapped in `@transaction.atomic`. | Enforce `quantity >= 1` and `<= available_stock`, add `update_cart` and `remove_from_cart` POST routes, guard `checkout` against empty carts, and wrap checkout in `@transaction.atomic`. |
| **BUG-4** | **HIGH** | `store/templates/store/verify_otp.html` | **Nested `<form>` tag** (`resend_otp` form inside verify OTP form). Browsers discard the inner form, so clicking **Resend OTP** submits the Verify OTP form instead. | Place the `Resend OTP` `<form>` outside/below the Verify `<form>`. |
| **BUG-5** | **HIGH** | `store/templates/store/base.html` | 1) `<div class="alert ...">` for `messages` is **never closed (`</div>` missing)**.<br>2) `HOME` `<li>` tag is unclosed.<br>3) `NIKE`, `ADIDAS`, `PUMA` navbar links are hardcoded `href="#"`.<br>4) Mobile hamburger menu `.navbar-toggler` is commented out. | Rebuild `base.html` and `_navbar.html` with valid semantic HTML5, dynamic brand/category/offers links, live cart count badge, and responsive Bootstrap 5 collapse menu. |
| **BUG-6** | **MEDIUM** | `footer.html` & `brand_products.html` | Both embed full `<!DOCTYPE html><html><head><body>...</body></html>` wrappers inside partial/child templates, and reference non-existent CSS files (`carousel.css`, `styles.css`). | Strip outer document tags from partials/children, delete broken CSS links, and move page CSS into `{% block extra_css %}` or a single clean stylesheet. |
| **BUG-7** | **MEDIUM** | `cart.html` & `checkout.html` | Line items display unit price (`₹{{ p.price }}`) instead of line subtotal (`unit_price × quantity`). Two duplicate templatetags (`cart_extras.py` & `cart_filters.py`) exist for the same filter. | Calculate line subtotals cleanly inside the `CartService` (no dict-lookup hacks needed in templates) and remove duplicate templatetags. |
| **BUG-8** | **MEDIUM** | `store/views.py` (`brand_products`, `profile`, `verify_login_otp`) | `Brand.objects.get(...)` throws 500 instead of 404; `profile` has N+1 queries and `View details →` link has no `href`; `verify_login_otp` and `cart_page` are orphaned dead code; `print()` debug statements left in views; unused `itertools`/`multiprocessing` imports. | Use `get_object_or_404`, add `OrderDetailView` (`/orders/<int:pk>/`), `prefetch_related('items__product')`, remove dead views/imports/prints. |

---

### 2.3 E-Commerce & Shoe-Domain Gaps

1. **No Offers / Discounts Engine** *(core user intent)*:
   - Missing `mrp_price` vs `offer_price` (or `discount_percent`), "Deals / Offers" landing & section, promo banners, and optional coupon codes.
2. **No Shoe Sizes or Stock Management**:
   - Customers cannot pick UK/US/Kids sizes, and there is no stock tracking per size (`Out of Stock`, `Only 2 left!`).
3. **No Dedicated Men / Women / Kids Storefront Pages or Filters**:
   - Currently you can only view `Brand + Category` (`/collection/nike/men/`) or all of one brand (`/brand/1/`). Users cannot browse **all Men's shoes**, **all Women's shoes**, **all Kids' shoes**, or **all Offers**, nor filter/sort by brand, price range, size, or discount.
4. **No Slugs / Clean URLs**:
   - URLs use integer IDs (`/brand/1/`, `/product/3/`) instead of SEO-friendly slugs (`/brand/nike/`, `/shoes/nike-air-force-1/`).
5. **No Wishlist / Saved Items or Product Ratings/Specs**:
   - Helpful lightweight additions (e.g., product highlights: Sole, Upper Material, Fit Type, Colorway; and optional user wishlist).
6. **Zero Automated Tests**:
   - `store/tests.py` is empty.

---

### 2.4 UI/UX & CSS Defects ("Nothing Compromised in Looks & User-Friendliness")

- **Non-Responsive Fixed Pixel Positioning**: `style.css` (`left: 1250px`, `margin-left: -275px`, `right: 210px`) and `navbar.css` (`position: fixed` on `.login-btn`) break on 13" laptops, tablets, and mobile phones.
- **Global CSS Collisions**:
  - `footer.css` applies `* { margin: 0; padding: 0; font-family: Arial, sans-serif; }` globally.
  - `style.css` puts white box + `padding: 25px` on **every `<form>`** (polluting search bars and inline cart forms).
  - `navbar.css` overrides Bootstrap `.btn` globally.
  - `home.css` shrinks `.col-md-4:hover` (`scale(0.90)`), making cards jump awkwardly on hover.
  - `log.css` sets fixed `width: 600px; height: 450px` on `.login-form` (overflows on mobile & signup) and hides `.btn-close` globally.
- **Contrast & Accessibility**:
  - `profile.css` puts black text `.order-link` on dark `#373636` cards.
  - `cart.css` pairs `#b8b5b5` cards with a harsh `#0d6bde` summary panel.
  - Missing `alt` attributes, focus states, ARIA labels, and consistent image aspect ratios (`object-fit: cover`/`contain` inside uniform containers).

---

## 3. Target Architecture & Design Pattern (Same Stack, Clean Modular MVT)

Instead of a 423-line monolithic `views.py`, adopt **Clean Modular MVT** inside `store/`:

```text
Shoe-Store-Repositoy/
├── manage.py
├── requirements.txt
├── .env.example
├── ENHANCEMENT_PLAN.md
├── shoes_store/
│   ├── settings.py          # Env-driven config, security headers, logging
│   └── urls.py
├── media/
│   ├── brands/              # KB-only brand logos/banners
│   ├── products/            # KB-only shoe images
│   └── banners/             # KB-only hero/offer banners
└── store/
    ├── admin.py             # Rich ModelAdmin, inlines, image previews, bulk offer actions
    ├── context_processors.py# nav_brands, nav_categories, cart_count
    ├── forms.py             # SignupForm, LoginForm, CheckoutForm, OTPForm, CouponForm
    ├── models.py            # Normalized schema (Brand, Category, Product, ProductSize, Coupon, Order, OrderItem, EmailOTP)
    ├── urls.py              # Namespaced (`app_name = 'store'`), slugged SEO routes
    ├── services/
    │   ├── cart.py          # CartService (session cart with product+size keys, subtotals, stock validation)
    │   ├── orders.py        # Atomic order creation, stock deduction, coupon application
    │   └── otp.py           # Secure OTP generation, expiry/attempt checks, email dispatch
    ├── views/
    │   ├── catalog.py       # Home, Catalog/Category/Brand/Offers listing + filters, Detail, Search
    │   ├── cart.py          # Cart view, add, update, remove, buy_now
    │   ├── checkout.py      # Checkout, order_success, order_detail, profile
    │   └── auth.py          # Signup, Login, Logout (POST), OTP verify/resend, Forgot/Reset password
    ├── migrations/
    ├── static/store/
    │   ├── css/theme.css    # Single cohesive design system (variables, layout, cards, auth, cart)
    │   ├── js/store.js      # Size selector, quantity steppers, toast auto-dismiss, image preview
    │   └── images/          # Optimized KB-sized static UI assets
    ├── templates/store/
    │   ├── base.html
    │   ├── partials/        # _navbar.html, _footer.html, _messages.html, _product_card.html, _pagination.html
    │   ├── catalog/         # home.html, product_list.html, product_detail.html
    │   ├── cart/            # cart.html, checkout.html, order_success.html, order_detail.html
    │   ├── account/         # profile.html, login.html, signup.html, verify_otp.html, forgot_password.html, reset_password.html
    └── tests/               # Models, CartService, Checkout atomic stock, Search, Auth/OTP tests
```

---

## 4. Target Data Model & Admin Upgrades

### 4.1 Normalized Models (`store/models.py`)
- **`Brand`**: `name` (unique), `slug` (unique), `image`, `tagline`, `is_featured`, `is_active`, `display_order`.
- **`Category`**: `name` (Men, Women, Kids — unique), `slug` (unique), `description`, `image`, `display_order`.
- **`Product`**:
  - `name`, `slug` (unique), `brand` (`ForeignKey`), `category` (`ForeignKey`), `sku`
  - `mrp_price` (`DecimalField`), `offer_price` (`DecimalField`, nullable — when `< mrp_price`, auto-computes `discount_percent` & `savings`)
  - `offer_label` (e.g. `"Festive Deal"`, `"Limited Drop"`, `"Flat 30% Off"`)
  - `description`, `colorway`, `material`, `image`
  - `is_featured`, `is_active`, `created_at`
  - Model properties: `effective_price`, `has_offer`, `discount_percent`, `total_stock`.
- **`ProductSize`**: `product` (`ForeignKey`, `related_name='sizes'`), `size` (e.g., `UK 6`, `UK 7`, `UK 8`, `UK 9`, `UK 10`, `UK 3K`, `UK 4K`, `UK 5K`), `stock` (`PositiveIntegerField`), unique constraint `(product, size)`.
- **`Coupon`** *(optional promo codes)*: `code` (unique uppercase), `discount_percent`, `min_order_amount`, `valid_until`, `is_active`.
- **`Order`**: `order_number` (readable e.g. `ORD-2026-0001`), `user`, `full_name`, `phone`, `address`, `city`, `pincode`, `status` (`Pending`, `Confirmed`, `Packed`, `Shipped`, `Delivered`, `Cancelled`), `payment_method` (`COD`), `subtotal`, `discount_amount`, `total_amount`, `coupon_code`, `created_at`.
- **`OrderItem`**: `order`, `product` (`PROTECT`), `product_name`, `brand_name`, `size`, `unit_price`, `quantity`.
- **`EmailOTP`**: `email`, `purpose` (`signup`, `reset`), `otp_hash` (or 6-digit code), `attempts`, `is_used`, `created_at`, `expires_at`.

### 4.2 Django Admin Enhancements (`store/admin.py`)
- **`ProductAdmin`**:
  - Thumbnail image preview in list & detail view.
  - Columns: thumbnail, `name`, `brand`, `category`, `mrp_price`, `offer_price`, `discount_percent`, `total_stock`, `is_featured`, `is_active`.
  - Inline **`ProductSizeInline`** (add UK sizes & stock counts right inside the product page).
  - Admin bulk actions: *"Apply 15% / 25% / 30% Offer"*, *"Clear Offer"*, *"Mark Featured"*, *"Deactivate"*.
- **`OrderAdmin`**:
  - Inline **`OrderItemInline`** (readonly snapshot lines).
  - Status filter & bulk actions (*"Mark Confirmed"*, *"Mark Shipped"*, *"Mark Delivered"*).
- **`BrandAdmin` & `CategoryAdmin`**: Prepopulated slugs, logo/image previews, product counts.

---

## 5. UI/UX & Visual Design System ("Sneaker Boutique" Aesthetic)

1. **Palette & Typography**:
   - Clean high-contrast modern footwear palette: Crisp Off-White canvas (`#F8F9FA`), Pure White product surfaces (`#FFFFFF`), Deep Charcoal (`#111827`) primary dark sections & typography, Electric Cobalt (`#2563EB`) primary interactive accent, and Vibrant Coral/Red (`#DC2626`) reserved exclusively for **% OFF / Hot Offer** badges.
   - Google Fonts (`Inter` + `Outfit` / `Plus Jakarta Sans`) via lightweight link, graceful system fallback.
2. **Responsive Navbar (`_navbar.html`)**:
   - Sticky top bar (`backdrop-filter: blur(12px)`), collapsible Bootstrap 5 mobile drawer.
   - Clear primary links: **Home · Men · Women · Kids · Brands (dropdown) · Offers 🔥**.
   - Integrated pill search bar (`Search shoes, brands...`).
   - Right cluster: **Cart icon + live item count badge**, **Profile / Orders** (authenticated) or **Login / Sign Up**.
3. **Homepage Journey (`home.html`)**:
   - **Hero Carousel**: Full-width responsive banner (380px–460px desktop, 220px mobile) with dark gradient overlay, headline, offer CTA button (*"Shop Offers"* / *"Explore Men"*), and slide indicators.
   - **Trust / Value Strip**: 4 clean icons (*100% Authentic Brands · Easy 7-Day Returns · Fast Pan-India Delivery · Cash on Delivery Available*).
   - **Shop by Category (Men / Women / Kids)**: 3 rich visual cards with hover zoom and item counts.
   - **Hot Deals & Offers Section**: Featured discounted shoes showing `OFFER BADGE (-25%)`, strikethrough MRP, bold selling price, and quick-view/detail CTA.
   - **Shop by Brand**: Clean grid of brand cards (Nike, Adidas, Puma, New Balance, Reebok, Vans, etc.) with crisp `object-fit: contain` logos.
   - **Featured Arrivals**: 8-card responsive product grid (`row-cols-2 row-cols-md-3 row-cols-lg-4`).
4. **Catalog & Filtering (`product_list.html`)**:
   - Unified filterable listing for `/shoes/`, `/men/`, `/women/`, `/kids/`, `/brand/<slug>/`, `/offers/`, and `/search/`.
   - Sidebar/top filter bar: **Brand**, **Category (Men/Women/Kids)**, **Size**, **Offers Only toggle**, **Price Range**, **Sort by (Featured, Price Low→High, Price High→Low, Biggest Discount)**.
5. **Product Detail Page (`product_detail.html`)**:
   - Crisp product image stage with offer badge, brand pill, category breadcrumb (`Home / Men / Nike / Air Force`).
   - Clear **MRP (strikethrough) + Offer Price + "You save ₹X (Y% OFF)"**.
   - Interactive **UK Size selector buttons** (disabled state if stock is 0 + low stock hint).
   - Quantity stepper (`-` / `+`) + **Add to Cart** + working **Buy Now** button.
   - Product details accordion/tabs (Description, Authenticity & Returns, Size Guide).
6. **Cart, Checkout & Profile**:
   - **Cart**: Item thumbnail, name, brand, selected size badge, inline `- / +` quantity update, Remove button, item subtotal, optional Coupon Code box, and clean Summary card (Subtotal, Savings, Delivery `FREE`, Total).
   - **Checkout**: Clean 2-column form with delivery fields (Name, Phone validation, Address, City, Pincode), Payment option (COD), and accurate itemized summary.
   - **Order Confirmation & Profile**: Displays real Order Number (`ORD-...`), itemized receipt, status badge pill (`Pending` / `Confirmed` / `Shipped` / `Delivered`), and working **View Details** page from Profile.

---

## 6. KB-Only Image Policy & Catalog Expansion Plan

### Strict Image Size Rule
- **Zero multi-MB AI-generated images.** Every brand logo, banner, and shoe product image must remain **lightweight in KB** (target **5 KB – 150 KB**, WebP/AVIF/optimized JPEG/PNG, strict max `< 250 KB`).
- Current repository assets are already **2.3 KB – 197.2 KB** across `media/` and `store/static/store/images/`—we will audit, deduplicate (`_czTcGfv`, `_1Z6GEBE`, `_4RHzz73` duplicates), and reuse/optimize only KB-sized assets.

### Planned Brand & Catalog Expansion (Men, Women, Kids + Offers)
Expand from `3` brands / `8` products to **6+ Brands** and **24–30+ Curated Products** balanced across **Men, Women, and Kids**, with realistic Indian pricing (`₹`) and active offers:
1. **Existing Brands Expanded**:
   - **Nike** (Men, Women, Kids — e.g. *Air Force 1*, *Pegasus*, *Vomero Plus*, *Court Borough Kids*, *Revolution / Downshifter*, using existing KB images in `media/products/` & `store/static/store/images/ni*.jpg`)
   - **Adidas** (Men, Women, Kids — e.g. *Superstar II*, *Superstar ADV*, *Breaknet Sleek*, *Marvel Spiderman Kids*, *Grand Court / Predator Football*, using `ad*.jpg`, `adi1.jpg`, `AG-Football-Shoes.avif`)
   - **Puma** (Men, Women, Kids — e.g. *Speedcat*, *Suede Palermo*, *Youth Suede Palermo Kids*, *Charles F. Stead Suede*, *Howzat Spike Junior*, using `pu*.jpg`, `pum*.jpg`)
2. **New Brands to Add** (with clean KB-sized SVG/PNG/WebP logos & KB-sized shoe imagery):
   - **New Balance** (Men, Women, Kids — lifestyle & running sneakers with launch offers)
   - **Reebok** (Men, Women, Kids — classics & training shoes with combo/seasonal offers)
   - **Skechers / Vans** (Men, Women, Kids — comfort slip-ons & skate classics with flat % discounts)

*(Note: Any new brand/product images added from our side will be verified `< 200 KB` each, or sourced cleanly as optimized KB assets/brand badges with zero bloated AI images.)*

---

## 7. Phased Implementation Roadmap

1. **Phase 1 — Consolidation & Security Baseline** *(Consolidation complete; next: secrets & cleanup)*
   - Remove nested `shoe-store/` duplicate cleanly after verification.
   - Add `.env.example`, `requirements.txt`, environment-driven `settings.py`, and fix `.gitignore`.
2. **Phase 2 — Domain Models, Migrations & Admin Upgrade**
   - Implement normalized `Brand`, `Category`, `Product` (with MRP/Offer price), `ProductSize`, `Coupon`, `Order`, `OrderItem`, `EmailOTP`.
   - Migrate cleanly while preserving existing brands, categories, products, and superuser.
   - Build upgraded `admin.py` with inlines, thumbnails, and bulk offer actions.
3. **Phase 3 — Service Layer, Forms & Thin Views**
   - Build `store/services/{cart,orders,otp}.py` and `store/forms.py`.
   - Rewrite views & namespaced `urls.py`; fix Search, Buy Now, Cart update/remove, Checkout atomicity, Logout POST, and OTP expiry/security.
4. **Phase 4 — Design System, Templates & UX Polish**
   - Build single responsive `theme.css` + `store.js` + modular `base.html` & `partials/`.
   - Implement Homepage (Hero, Categories, Hot Offers, Brands, Featured), Filterable Catalog, Product Detail (size picker + offer breakdown), Cart, Checkout, Order Detail, Profile, and Auth pages.
5. **Phase 5 — Catalog Seeding & Verification**
   - Build idempotent `python manage.py seed_store` command seeding 6 brands, Men/Women/Kids categories, 24+ shoes with sizes, stock, active offers, and KB-only images.
   - Write comprehensive Django `TestCase` suite (`models`, `services`, `cart`, `checkout`, `search`, `otp`, `admin`) and run `manage.py check`, `manage.py test`, and live local browser/HTTP smoke checks.

6. **Phase 6 — Flagship UI Uniqueness & UX Safety Upgrade**
   - **Logout Confirmation Modal**: Replace instant-submit logout buttons in `_navbar.html` and `profile.html` with a shared `#logoutConfirmModal` in `base.html` (`POST` + CSRF protected).
   - **Top Click-to-Copy Promo Bar + Floating Glass Toast Stack**: Add `_promo_bar.html` (`SHOE10` click-to-copy) above the navbar and convert `_messages.html` into non-shifting fixed floating toasts with animated auto-dismiss progress bars.
   - **Interactive Split Sneaker-Spotlight Hero**: Replace the generic banner carousel in `home.html` with an asymmetric 2-column sneaker drop stage featuring live spotlight switching across featured offer shoes, radial pedestal lighting, and category quick-entry pills.
   - **Editorial Category Cards & Size Hints**: Upgrade Men/Women/Kids category tiles and add zero-query prefetched size chips on `_product_card.html` + `/` keyboard search focus.

