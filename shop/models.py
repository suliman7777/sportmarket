from decimal import Decimal

from django.conf import settings
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import F, Sum


class Profile(models.Model):
    CUSTOMER, MANAGER, ADMIN = "customer", "manager", "admin"
    ROLES = [(CUSTOMER, "Покупатель"), (MANAGER, "Менеджер"), (ADMIN, "Администратор")]

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")
    role = models.CharField("Роль", max_length=10, choices=ROLES, default=CUSTOMER)
    phone = models.CharField("Телефон", max_length=30, blank=True)
    address = models.CharField("Адрес доставки", max_length=200, blank=True)

    def __str__(self):
        return f"{self.user.username} ({self.get_role_display()})"


class Category(models.Model):
    name = models.CharField("Название", max_length=80, unique=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "категория"
        verbose_name_plural = "категории"

    def __str__(self):
        return self.name

    @property
    def details(self):
        return f"Товаров: {self.products.count()}"


class Supplier(models.Model):
    name = models.CharField("Название", max_length=120)
    phone = models.CharField("Телефон", max_length=30, blank=True)
    email = models.EmailField("Email", blank=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "поставщик"
        verbose_name_plural = "поставщики"

    def __str__(self):
        return self.name

    @property
    def details(self):
        return " · ".join(x for x in (self.phone, self.email) if x) or "—"


class Product(models.Model):
    name = models.CharField("Название", max_length=150)
    description = models.TextField("Описание", blank=True)
    price = models.DecimalField("Цена, ₸", max_digits=10, decimal_places=2,
                                validators=[MinValueValidator(Decimal("0.01"))])
    stock = models.PositiveIntegerField("Остаток на складе", default=0)
    category = models.ForeignKey(Category, verbose_name="Категория", on_delete=models.PROTECT,
                                 related_name="products")
    supplier = models.ForeignKey(Supplier, verbose_name="Поставщик", on_delete=models.SET_NULL,
                                 null=True, blank=True, related_name="products")
    is_active = models.BooleanField("Показывать в каталоге", default=True)
    created = models.DateTimeField(auto_now_add=True)
    image = models.ImageField("Фото", upload_to="products/", blank=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "товар"
        verbose_name_plural = "товары"

    def __str__(self):
        return self.name

    @property
    def hue(self):
        return (self.category_id * 47) % 360

    @property
    def is_low(self):
        return self.stock <= settings.LOW_STOCK_LIMIT


class Order(models.Model):
    PENDING, COMPLETED, CANCELLED = "pending", "completed", "cancelled"
    STATUSES = [(PENDING, "В обработке"), (COMPLETED, "Выполнен"), (CANCELLED, "Отменён")]

    customer = models.ForeignKey(User, verbose_name="Покупатель", on_delete=models.PROTECT,
                                 related_name="orders")
    employee = models.ForeignKey(User, verbose_name="Сотрудник", on_delete=models.SET_NULL,
                                 null=True, blank=True, related_name="handled_orders")
    created = models.DateTimeField("Дата", auto_now_add=True)
    status = models.CharField("Статус", max_length=10, choices=STATUSES, default=PENDING)
    address = models.CharField("Адрес доставки", max_length=200, blank=True)

    class Meta:
        ordering = ["-created"]
        verbose_name = "заказ"
        verbose_name_plural = "заказы"

    def __str__(self):
        return f"Заказ №{self.pk}"

    @property
    def total(self):
        return self.items.aggregate(t=Sum(F("quantity") * F("unit_price")))["t"] or Decimal("0")


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="order_items")
    quantity = models.PositiveIntegerField("Кол-во", validators=[MinValueValidator(1)])
    unit_price = models.DecimalField("Цена на момент покупки", max_digits=10, decimal_places=2)

    @property
    def subtotal(self):
        return self.quantity * self.unit_price
