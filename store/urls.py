from django.urls import path

from store import views

app_name = 'store'

urlpatterns = [
    path('', views.home, name='home'),
    path('shoes/', views.product_list, name='product_list'),
    path('offers/', views.offers_list, name='offers'),
    path('category/<slug:slug>/', views.category_products, name='category_products'),
    path('brand/<slug:slug>/', views.brand_products, name='brand_products'),
    path('brand-id/<int:brand_id>/', views.brand_products_by_id, name='brand_products_by_id'),
    path('collection/<str:brand>/<str:category>/', views.collection, name='collection'),
    path('shoes/<slug:slug>/', views.product_detail, name='detail'),
    path('product/<int:pk>/', views.product_detail_by_id, name='detail_by_id'),
    path('search/', views.search, name='search'),

    # Cart & Checkout
    path('cart/', views.cart_view, name='cart'),
    path('cart/add/<int:pk>/', views.add_to_cart, name='add_to_cart'),
    path('cart/update/', views.update_cart, name='update_cart'),
    path('cart/remove/', views.remove_from_cart, name='remove_from_cart'),
    path('cart/coupon/', views.apply_coupon, name='apply_coupon'),
    path('checkout/', views.checkout, name='checkout'),
    path('order-success/', views.order_success, name='order_success'),
    path('orders/<str:order_number>/', views.order_detail, name='order_detail'),

    # Account & OTP Auth
    path('signup/', views.signup, name='signup'),
    path('verify-signup-otp/', views.verify_signup_otp, name='verify_signup_otp'),
    path('login/', views.login_request, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('resend-otp/', views.resend_otp, name='resend_otp'),
    path('forgot-password/', views.forgot_password, name='forgot_password'),
    path('verify-forgot-otp/', views.verify_forgot_otp, name='verify_forgot_otp'),
    path('reset-password/', views.reset_password, name='reset_password'),
    path('profile/', views.profile, name='profile'),
]
