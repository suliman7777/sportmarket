from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import Category, Order, Product, Profile


class ShopFlowTests(TestCase):
    def setUp(self):
        self.cat = Category.objects.create(name="Бег")
        self.p = Product.objects.create(name="Кроссовки", price=1000, stock=5, category=self.cat)
        self.admin = User.objects.create_user("adm", password="pw123456", is_superuser=True)
        self.mgr = User.objects.create_user("mgr", password="pw123456")
        self.mgr.profile.role = Profile.MANAGER
        self.mgr.profile.save()
        self.cust = User.objects.create_user("cus", password="pw123456")

    def login(self, user):
        self.client.login(username=user.username, password="pw123456")

    def test_public_pages(self):
        for name in ("catalog", "login", "register", "cart"):
            self.assertEqual(self.client.get(reverse(name)).status_code, 200)
        self.assertEqual(self.client.get(reverse("product_detail", args=[self.p.pk])).status_code, 200)
        self.assertRedirects(self.client.get(reverse("my_orders")), "/login/?next=/orders/")

    def test_roles_redirect_and_access(self):
        self.login(self.cust)
        self.assertEqual(self.client.get(reverse("manager_dashboard")).status_code, 403)
        self.assertEqual(self.client.get(reverse("admin_dashboard")).status_code, 403)
        self.client.logout()
        self.login(self.mgr)
        self.assertRedirects(self.client.get(reverse("after_login")), reverse("manager_dashboard"))
        self.assertEqual(self.client.get(reverse("admin_dashboard")).status_code, 403)
        for name in ("manager_dashboard", "manager_products", "manager_orders", "category_list",
                     "supplier_list", "reports", "product_new"):
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)
        self.client.logout()
        self.login(self.admin)
        self.assertRedirects(self.client.get(reverse("after_login")), reverse("admin_dashboard"))
        for name in ("admin_dashboard", "user_list", "user_new", "manager_products", "reports"):
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)

    def test_order_cycle_stock(self):
        self.login(self.cust)
        self.client.post(reverse("cart_add", args=[self.p.pk]), {"qty": 3})
        self.assertEqual(self.client.get(reverse("cart")).status_code, 200)
        r = self.client.post(reverse("checkout"))
        order = Order.objects.get()
        self.assertRedirects(r, reverse("order_detail", args=[order.pk]))
        self.p.refresh_from_db()
        self.assertEqual(self.p.stock, 2)
        self.assertEqual(order.total, 3000)
        self.assertEqual(self.client.get(reverse("my_orders")).status_code, 200)
        self.client.post(reverse("order_action", args=[order.pk, "cancel"]))
        self.p.refresh_from_db()
        self.assertEqual(self.p.stock, 5)          # товар вернулся на склад
        self.assertEqual(Order.objects.get().status, Order.CANCELLED)

    def test_not_enough_stock_rolls_back(self):
        self.login(self.cust)
        s = self.client.session
        s["cart"] = {str(self.p.pk): 99}
        s.save()
        self.client.post(reverse("checkout"))
        self.assertEqual(Order.objects.count(), 0)
        self.p.refresh_from_db()
        self.assertEqual(self.p.stock, 5)

    def test_foreign_order_forbidden_and_manager_completes(self):
        other = User.objects.create_user("o", password="pw123456")
        self.login(other)
        self.client.post(reverse("cart_add", args=[self.p.pk]), {"qty": 1})
        self.client.post(reverse("checkout"))
        order = Order.objects.get()
        self.client.logout()
        self.login(self.cust)
        self.assertEqual(self.client.get(reverse("order_detail", args=[order.pk])).status_code, 403)
        self.assertEqual(self.client.post(reverse("order_action", args=[order.pk, "cancel"])).status_code, 403)
        self.client.logout()
        self.login(self.mgr)
        self.client.post(reverse("order_action", args=[order.pk, "complete"]))
        order.refresh_from_db()
        self.assertEqual((order.status, order.employee), (Order.COMPLETED, self.mgr))

    def test_manager_crud_and_admin_users(self):
        self.login(self.mgr)
        r = self.client.post(reverse("product_new"), {"name": "Мяч", "category": self.cat.pk, "price": "500",
                                                      "stock": 3, "description": "", "is_active": "on"})
        self.assertEqual(r.status_code, 302)
        pr = Product.objects.get(name="Мяч")
        self.client.post(reverse("product_toggle", args=[pr.pk]))
        pr.refresh_from_db()
        self.assertFalse(pr.is_active)
        self.client.logout()
        self.login(self.admin)
        self.client.post(reverse("user_new"), {"username": "new", "first_name": "Н", "email": "a@b.kz",
                                               "role": "manager", "password": "secret123", "is_active": "on"})
        self.assertEqual(User.objects.get(username="new").profile.role, Profile.MANAGER)
        r = self.client.post(reverse("user_edit", args=[self.admin.pk]), {
            "username": "adm", "first_name": "", "email": "", "role": "customer", "is_active": "on"})
        self.assertEqual(r.status_code, 200)       # нельзя понизить самого себя

    def test_registration(self):
        r = self.client.post(reverse("register"), {"username": "newbie", "first_name": "Ли", "email": "l@l.kz",
                                                   "password1": "StrongPass77", "password2": "StrongPass77"})
        self.assertRedirects(r, reverse("catalog"))
        self.assertEqual(User.objects.get(username="newbie").profile.role, Profile.CUSTOMER)
