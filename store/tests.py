from datetime import timedelta
from decimal import Decimal
import shutil
import tempfile

from django.contrib.auth.models import User
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from store.models import Brand, Category, Coupon, EmailOTP, Order, Product, ProductSize

TEST_MEDIA_ROOT = tempfile.mkdtemp(prefix='shoestore_test_media_')


def _tiny_gif(name: str = 'test.gif') -> SimpleUploadedFile:
    content = (
        b'GIF89a\x01\x00\x01\x00\x80\x00\x00\x00\x00\x00\xff\xff\xff!'
        b'\xf9\x04\x01\x00\x00\x00\x00,\x00\x00\x00\x00\x01\x00\x01\x00\x00\x02\x02D\x01\x00;'
    )
    return SimpleUploadedFile(name, content, content_type='image/gif')


@override_settings(
    EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
    MEDIA_ROOT=TEST_MEDIA_ROOT,
)
class StorefrontIntegrationTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEST_MEDIA_ROOT, ignore_errors=True)
    def setUp(self):
        self.brand = Brand.objects.create(name='Nike', slug='nike', image=_tiny_gif('nike.gif'))
        self.brand_other = Brand.objects.create(name='Puma', slug='puma', image=_tiny_gif('puma.gif'))
        self.cat_men = Category.objects.create(name='Men', slug='men', display_order=1)
        self.cat_kids = Category.objects.create(name='Kids', slug='kids', display_order=2)

        self.offer_shoe = Product.objects.create(
            name='Air Force Test',
            slug='nike-air-force-test',
            brand=self.brand,
            category=self.cat_men,
            price=Decimal('6000.00'),
            mrp_price=Decimal('8000.00'),
            offer_label='25% Off',
            description='Classic sneaker',
            image=_tiny_gif('af1.gif'),
            is_featured=True,
        )
        self.size_8 = ProductSize.objects.create(product=self.offer_shoe, size='UK 8', stock=5)
        self.size_9 = ProductSize.objects.create(product=self.offer_shoe, size='UK 9', stock=0)

        self.regular_shoe = Product.objects.create(
            name='Junior Speed',
            slug='puma-junior-speed',
            brand=self.brand_other,
            category=self.cat_kids,
            price=Decimal('3000.00'),
            mrp_price=Decimal('3000.00'),
            description='Kids shoe',
            image=_tiny_gif('puma_kids.gif'),
        )
        ProductSize.objects.create(product=self.regular_shoe, size='UK 4K', stock=3)

        self.coupon = Coupon.objects.create(
            code='SHOE10', discount_percent=10, min_order_amount=Decimal('2000.00'), is_active=True
        )
        self.user = User.objects.create_user(username='buyer1', email='buyer1@example.com', password='StrongPass!123')
        self.other_user = User.objects.create_user(username='buyer2', email='buyer2@example.com', password='StrongPass!123')

    def test_offer_math_properties(self):
        self.assertTrue(self.offer_shoe.has_offer)
        self.assertEqual(self.offer_shoe.discount_percent, 25)
        self.assertEqual(self.offer_shoe.savings, Decimal('2000.00'))
        self.assertEqual(self.offer_shoe.total_stock, 5)
        self.assertFalse(self.regular_shoe.has_offer)

    def test_catalog_views_and_search_foreign_key(self):
        home_res = self.client.get(reverse('store:home'))
        self.assertEqual(home_res.status_code, 200)
        self.assertContains(home_res, 'hero-spotlight-stage')
        self.assertContains(home_res, 'data-copy-code="SHOE10"')
        self.assertContains(home_res, 'id="storeSettingsDrawer"')
        self.assertContains(home_res, 'id="navSettingsBtn"')
        self.assertNotContains(home_res, 'logoutConfirmModal')

        self.assertEqual(self.client.get(reverse('store:category_products', args=['men'])).status_code, 200)
        self.assertEqual(self.client.get(reverse('store:brand_products', args=['nike'])).status_code, 200)
        self.assertEqual(self.client.get(reverse('store:collection', args=['nike', 'men'])).status_code, 200)

        # Search by brand name (ForeignKey) must succeed cleanly
        res_search = self.client.get(reverse('store:search'), {'q': 'Nike'})
        self.assertEqual(res_search.status_code, 200)
        self.assertContains(res_search, 'Air Force Test')
        self.assertNotContains(res_search, 'Junior Speed')

        res_offers = self.client.get(reverse('store:offers'))
        self.assertContains(res_offers, 'Air Force Test')
        self.assertNotContains(res_offers, 'Junior Speed')

        # Partial Load More JSON endpoint returns structured payload
        partial_res = self.client.get(reverse('store:product_list'), {'page': 1, 'partial': '1'})
        self.assertEqual(partial_res.status_code, 200)
        payload = partial_res.json()
        self.assertIn('html', payload)
        self.assertEqual(payload['total_results'], 2)
        self.assertFalse(payload['has_next'])

    def test_cart_add_update_remove_stock_validation_and_buy_now(self):
        add_url = reverse('store:add_to_cart', args=[self.offer_shoe.id])

        # Reject out-of-stock size
        self.client.post(add_url, {'size': 'UK 9', 'quantity': 1})
        self.assertEqual(self.client.session.get('cart', {}), {})

        # Reject negative quantity
        self.client.post(add_url, {'size': 'UK 8', 'quantity': -3})
        self.assertEqual(self.client.session.get('cart', {}), {})

        # Reject exceeding available stock (5)
        self.client.post(add_url, {'size': 'UK 8', 'quantity': 8})
        self.assertEqual(self.client.session.get('cart', {}), {})

        # Valid add
        res = self.client.post(add_url, {'size': 'UK 8', 'quantity': 2})
        self.assertRedirects(res, reverse('store:cart'))
        self.assertEqual(self.client.session['cart'][f'{self.offer_shoe.id}:UK 8'], 2)

        # Update quantity
        self.client.post(reverse('store:update_cart'), {'key': f'{self.offer_shoe.id}:UK 8', 'quantity': 3})
        self.assertEqual(self.client.session['cart'][f'{self.offer_shoe.id}:UK 8'], 3)

        # Apply coupon SHOE10
        self.client.post(reverse('store:apply_coupon'), {'coupon_code': 'SHOE10'})
        cart_res = self.client.get(reverse('store:cart'))
        self.assertEqual(cart_res.context['subtotal'], Decimal('18000.00'))
        self.assertEqual(cart_res.context['coupon_discount'], Decimal('1800.00'))
        self.assertEqual(cart_res.context['total'], Decimal('16200.00'))

        # Remove item
        self.client.post(reverse('store:remove_from_cart'), {'key': f'{self.offer_shoe.id}:UK 8'})
        self.assertEqual(self.client.session.get('cart', {}), {})

        # Buy Now goes straight to checkout (after login redirect)
        buy_res = self.client.post(add_url, {'size': 'UK 8', 'quantity': 1, 'action': 'buy_now'})
        self.assertRedirects(buy_res, reverse('store:checkout'), fetch_redirect_response=False)

    def test_atomic_checkout_and_order_isolation(self):
        self.client.force_login(self.user)

        # Empty cart cannot checkout
        empty_res = self.client.get(reverse('store:checkout'))
        self.assertRedirects(empty_res, reverse('store:product_list'))

        # Add 2 pairs of UK 8 and checkout with SHOE10
        self.client.post(
            reverse('store:add_to_cart', args=[self.offer_shoe.id]),
            {'size': 'UK 8', 'quantity': 2},
        )
        self.client.post(reverse('store:apply_coupon'), {'coupon_code': 'SHOE10'})
        res = self.client.post(
            reverse('store:checkout'),
            {
                'full_name': 'Buyer One',
                'phone': '9876543210',
                'address': '12 MG Road',
                'city': 'Bengaluru',
                'pincode': '560001',
                'payment_method': Order.PAYMENT_COD,
            },
        )
        self.assertRedirects(res, reverse('store:order_success'))

        order = Order.objects.get(user=self.user)
        self.assertEqual(order.subtotal, Decimal('12000.00'))
        self.assertEqual(order.discount_amount, Decimal('1200.00'))
        self.assertEqual(order.total_amount, Decimal('10800.00'))
        self.assertEqual(order.items.count(), 1)
        self.assertEqual(order.items.first().size, 'UK 8')

        # Stock deducted from 5 -> 3
        self.size_8.refresh_from_db()
        self.assertEqual(self.size_8.stock, 3)

        # Cart cleared
        self.assertEqual(self.client.session.get('cart', {}), {})

        # Owner can view receipt, another user gets 404
        detail_url = reverse('store:order_detail', args=[order.order_number])
        self.assertEqual(self.client.get(detail_url).status_code, 200)
        self.client.force_login(self.other_user)
        self.assertEqual(self.client.get(detail_url).status_code, 404)

    def test_signup_otp_flow_and_post_logout(self):
        res = self.client.post(
            reverse('store:signup'),
            {
                'username': 'newrunner',
                'email': 'runner@example.com',
                'password': 'VeryStrongPassword!99',
                'confirm_password': 'VeryStrongPassword!99',
            },
        )
        self.assertRedirects(res, reverse('store:verify_signup_otp'))
        # Never store plaintext password in session
        self.assertNotIn('signup_password', self.client.session)

        user = User.objects.get(username='newrunner')
        self.assertFalse(user.is_active)
        self.assertEqual(len(mail.outbox), 1)

        otp_row = EmailOTP.objects.get(email='runner@example.com', purpose=EmailOTP.PURPOSE_SIGNUP)
        # Simulate expiry then resend to verify created_at refreshes
        EmailOTP.objects.filter(pk=otp_row.pk).update(created_at=timezone.now() - timedelta(minutes=10))
        self.client.post(reverse('store:resend_otp'))
        otp_row.refresh_from_db()
        self.assertFalse(otp_row.is_expired(5))

        verify_res = self.client.post(reverse('store:verify_signup_otp'), {'otp': otp_row.otp})
        self.assertRedirects(verify_res, reverse('store:login'))
        user.refresh_from_db()
        self.assertTrue(user.is_active)

        # Login with email works too, and authenticated pages render Logout Confirmation Modal & floating toast
        login_res = self.client.post(
            reverse('store:login'),
            {'username': 'runner@example.com', 'password': 'VeryStrongPassword!99'},
            follow=True,
        )
        self.assertEqual(login_res.status_code, 200)
        self.assertContains(login_res, 'id="logoutConfirmModal"')
        self.assertContains(login_res, 'toast-stack')

        # GET logout blocked (405), POST logout succeeds
        self.assertEqual(self.client.get(reverse('store:logout')).status_code, 405)
        self.assertRedirects(self.client.post(reverse('store:logout')), reverse('store:home'))

    def test_admin_panel_views_accessible_for_staff(self):
        admin_user = User.objects.create_superuser('admin_test', 'admin@example.com', 'AdminPass!123')
        self.client.force_login(admin_user)
        self.assertEqual(self.client.get('/admin/store/product/').status_code, 200)
        self.assertEqual(self.client.get('/admin/store/brand/').status_code, 200)
        self.assertEqual(self.client.get('/admin/store/order/').status_code, 200)
