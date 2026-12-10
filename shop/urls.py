from django.contrib.auth import views as auth
from django.urls import path

from . import views as v

urlpatterns = [
    # общие
    path("", v.catalog, name="catalog"),
    path("product/<int:pk>/", v.product_detail, name="product_detail"),
    path("login/", auth.LoginView.as_view(template_name="registration/login.html"), name="login"),
    path("logout/", auth.LogoutView.as_view(), name="logout"),
    path("register/", v.register, name="register"),
    path("after-login/", v.after_login, name="after_login"),
    # покупатель
    path("cart/", v.cart_view, name="cart"),
    path("cart/add/<int:pk>/", v.cart_add, name="cart_add"),
    path("cart/set/<int:pk>/", v.cart_set, name="cart_set"),
    path("cart/remove/<int:pk>/", v.cart_remove, name="cart_remove"),
    path("cart/checkout/", v.checkout, name="checkout"),
    path("orders/", v.my_orders, name="my_orders"),
    path("orders/<int:pk>/", v.order_detail, name="order_detail"),
    path("orders/<int:pk>/<str:action>/", v.order_action, name="order_action"),
    path("profile/", v.profile, name="profile"),
    # менеджер
    path("manager/", v.manager_dashboard, name="manager_dashboard"),
    path("manager/products/", v.ProductList.as_view(), name="manager_products"),
    path("manager/products/new/", v.ProductCreate.as_view(), name="product_new"),
    path("manager/products/<int:pk>/edit/", v.ProductUpdate.as_view(), name="product_edit"),
    path("manager/products/<int:pk>/toggle/", v.product_toggle, name="product_toggle"),
    path("manager/orders/", v.manager_orders, name="manager_orders"),
    path("manager/categories/", v.CategoryList.as_view(), name="category_list"),
    path("manager/categories/new/", v.CategoryCreate.as_view(), name="category_new"),
    path("manager/categories/<int:pk>/edit/", v.CategoryUpdate.as_view(), name="category_edit"),
    path("manager/suppliers/", v.SupplierList.as_view(), name="supplier_list"),
    path("manager/suppliers/new/", v.SupplierCreate.as_view(), name="supplier_new"),
    path("manager/suppliers/<int:pk>/edit/", v.SupplierUpdate.as_view(), name="supplier_edit"),
    path("manager/reports/", v.reports, name="reports"),
    # администратор
    path("panel/", v.admin_dashboard, name="admin_dashboard"),
    path("panel/users/", v.UserList.as_view(), name="user_list"),
    path("panel/users/new/", v.UserCreate.as_view(), name="user_new"),
    path("panel/users/<int:pk>/edit/", v.UserUpdate.as_view(), name="user_edit"),
]
