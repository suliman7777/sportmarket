from decimal import Decimal
from urllib.parse import urlencode
from django.db import IntegrityError, transaction
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.models import User
from django.core.paginator import Paginator
from django.conf import settings
from django.db.models import Count, F, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, ListView, UpdateView

from . import services
from .decorators import STAFF, RoleMixin, role_required, user_role
from .forms import (CategoryForm, ProductForm, ProfileForm, RegisterForm,
                    StaffUserForm, SupplierForm)
from .models import Category, Order, OrderItem, Product, Profile, Supplier

def _qs(request):
    """Параметры фильтра без номера страницы — для ссылок пагинации."""
    return urlencode({k: v for k, v in request.GET.items() if k != "page" and v})


REVENUE = Sum(F("items__quantity") * F("items__unit_price"))


# ====================== общие страницы ======================
def after_login(request):
    """После входа каждая роль попадает в своё окно."""
    role = user_role(request.user)
    if role == Profile.ADMIN:
        return redirect("admin_dashboard")
    if role == Profile.MANAGER:
        return redirect("manager_dashboard")
    return redirect("catalog")


def register(request):
    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                user = form.save()
        except IntegrityError:
            form.add_error("username", "Пользователь с таким именем уже существует. Попробуйте войти.")
        else:
            login(request, user)
            messages.success(request, "Добро пожаловать в Спорт-Маркет!")
            return redirect("catalog")
    return render(request, "registration/register.html", {"form": form})


# ====================== покупатель ======================
def catalog(request):
    products = Product.objects.filter(is_active=True).select_related("category")
    q = request.GET.get("q", "").strip()
    cat = request.GET.get("category", "")
    sort = request.GET.get("sort", "name")
    if q:
        products = products.filter(Q(name__icontains=q) | Q(description__icontains=q))
    if cat.isdigit():
        products = products.filter(category_id=cat)
    if request.GET.get("in_stock"):
        products = products.filter(stock__gt=0)
    products = products.order_by({"price_asc": "price", "price_desc": "-price"}.get(sort, "name"))
    page = Paginator(products, 9).get_page(request.GET.get("page"))
    params = {k: v for k, v in request.GET.items() if k != "page" and v}
    return render(request, "shop/catalog.html", {
        "page": page, "categories": Category.objects.all(), "q": q, "cat": cat, "sort": sort,
        "in_stock": request.GET.get("in_stock"), "qs": urlencode(params)})


def product_detail(request, pk):
    product = get_object_or_404(Product, pk=pk, is_active=True)
    return render(request, "shop/product_detail.html", {"product": product})


def cart_view(request):
    lines, total = services.cart_lines(request)
    return render(request, "shop/cart.html", {"lines": lines, "total": total})


@require_POST
def cart_add(request, pk):
    product = get_object_or_404(Product, pk=pk, is_active=True)
    cart = services.get_cart(request)
    try:
        qty = max(1, int(request.POST.get("qty", 1)))
    except ValueError:
        qty = 1
    new = min(cart.get(str(pk), 0) + qty, product.stock)
    if new <= 0:
        messages.error(request, "Этого товара сейчас нет на складе.")
    else:
        cart[str(pk)] = new
        request.session.modified = True
        messages.success(request, f"«{product.name}» в корзине ({new} шт.).")
    return redirect(request.POST.get("next") or "cart")


@require_POST
def cart_set(request, pk):
    cart = services.get_cart(request)
    product = get_object_or_404(Product, pk=pk)
    try:
        qty = int(request.POST.get("qty", 1))
    except ValueError:
        qty = 1
    if qty <= 0:
        cart.pop(str(pk), None)
    else:
        cart[str(pk)] = min(qty, product.stock)
    request.session.modified = True
    return redirect("cart")


@require_POST
def cart_remove(request, pk):
    services.get_cart(request).pop(str(pk), None)
    request.session.modified = True
    return redirect("cart")


@role_required(Profile.CUSTOMER, Profile.MANAGER, Profile.ADMIN)
@require_POST
def checkout(request):
    cart = {k: v for k, v in services.get_cart(request).items()}
    try:
        order = services.create_order(request.user, cart)
    except services.OrderError as e:
        messages.error(request, str(e))
        return redirect("cart")
    request.session["cart"] = {}
    messages.success(request, f"Заказ №{order.pk} оформлен. Спасибо!")
    return redirect("order_detail", pk=order.pk)


@role_required(Profile.CUSTOMER, Profile.MANAGER, Profile.ADMIN)
def my_orders(request):
    orders = Order.objects.filter(customer=request.user).annotate(total_sum=REVENUE).order_by("-created")
    return render(request, "shop/my_orders.html", {"orders": orders})


@role_required(Profile.CUSTOMER, Profile.MANAGER, Profile.ADMIN)
def order_detail(request, pk):
    order = get_object_or_404(Order.objects.select_related("customer", "employee"), pk=pk)
    is_staff = user_role(request.user) in STAFF
    if order.customer != request.user and not is_staff:
        return render(request, "403.html", status=403)
    items = order.items.select_related("product")
    return render(request, "shop/order_detail.html", {"order": order, "items": items, "is_staff": is_staff})


@role_required(Profile.CUSTOMER, Profile.MANAGER, Profile.ADMIN)
@require_POST
def order_action(request, pk, action):
    order = get_object_or_404(Order, pk=pk)
    is_staff = user_role(request.user) in STAFF
    if order.customer != request.user and not is_staff:
        return render(request, "403.html", status=403)
    try:
        if action == "cancel":
            if not is_staff and order.status != Order.PENDING:
                raise services.OrderError("Отменить можно только заказ в обработке.")
            services.cancel_order(order)
            messages.success(request, f"Заказ №{order.pk} отменён, товар вернулся на склад.")
        elif action == "complete" and is_staff:
            services.complete_order(order, request.user)
            messages.success(request, f"Заказ №{order.pk} выполнен.")
    except services.OrderError as e:
        messages.error(request, str(e))
    nxt = request.POST.get("next")
    return redirect(nxt) if nxt else redirect("order_detail", pk=order.pk)


@role_required(Profile.CUSTOMER, Profile.MANAGER, Profile.ADMIN)
def profile(request):
    p = request.user.profile
    form = ProfileForm(request.POST or None, initial={
        "first_name": request.user.first_name, "email": request.user.email,
        "phone": p.phone, "address": p.address})
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        request.user.first_name, request.user.email = d["first_name"], d["email"]
        request.user.save()
        p.phone, p.address = d["phone"], d["address"]
        p.save()
        messages.success(request, "Профиль сохранён.")
        return redirect("profile")
    return render(request, "shop/profile.html", {"form": form})


# ====================== менеджер ======================
@role_required(*STAFF)
def manager_dashboard(request):
    done = Order.objects.filter(status=Order.COMPLETED).aggregate(s=REVENUE)["s"] or 0
    low = Product.objects.filter(is_active=True, stock__lte=settings.LOW_STOCK_LIMIT)
    pending = Order.objects.filter(status=Order.PENDING).select_related("customer").annotate(total_sum=REVENUE).order_by("-created")
    return render(request, "manager/dashboard.html", {
        "pending": pending[:8], "pending_count": pending.count(), "low": low[:8], "low_count": low.count(),
        "revenue": done, "products_count": Product.objects.filter(is_active=True).count()})


class StaffMixin(RoleMixin):
    roles = STAFF


class ProductList(StaffMixin, ListView):
    template_name = "manager/products.html"
    paginate_by = 15

    def get_queryset(self):
        qs = Product.objects.select_related("category", "supplier")
        q, f = self.request.GET.get("q", "").strip(), self.request.GET.get("f", "")
        if q:
            qs = qs.filter(name__icontains=q)
        if f == "low":
            qs = qs.filter(stock__lte=settings.LOW_STOCK_LIMIT)
        elif f == "hidden":
            qs = qs.filter(is_active=False)
        return qs

    def get_context_data(self, **kw):
        ctx = super().get_context_data(**kw)
        ctx.update(q=self.request.GET.get("q", ""), f=self.request.GET.get("f", ""), qs=_qs(self.request))
        return ctx


class FormMixin(StaffMixin):
    template_name = "shop/form.html"
    title = ""
    back = "manager_dashboard"

    def get_context_data(self, **kw):
        ctx = super().get_context_data(**kw)
        ctx.update(title=self.title, back=self.back)
        return ctx

    def form_valid(self, form):
        messages.success(self.request, "Сохранено.")
        return super().form_valid(form)


class ProductCreate(FormMixin, CreateView):
    model, form_class, title = Product, ProductForm, "Новый товар"
    success_url, back = reverse_lazy("manager_products"), "manager_products"


class ProductUpdate(FormMixin, UpdateView):
    model, form_class, title = Product, ProductForm, "Редактирование товара"
    success_url, back = reverse_lazy("manager_products"), "manager_products"


@role_required(*STAFF)
@require_POST
def product_toggle(request, pk):
    p = get_object_or_404(Product, pk=pk)
    p.is_active = not p.is_active
    p.save(update_fields=["is_active"])
    messages.success(request, f"«{p.name}»: " + ("показан в каталоге." if p.is_active else "скрыт из каталога."))
    return redirect(request.POST.get("next") or "manager_products")


@role_required(*STAFF)
def manager_orders(request):
    status = request.GET.get("status", "")
    orders = Order.objects.select_related("customer").annotate(total_sum=REVENUE).order_by("-created")
    if status in dict(Order.STATUSES):
        orders = orders.filter(status=status)
    page = Paginator(orders, 15).get_page(request.GET.get("page"))
    return render(request, "manager/orders.html", {"page": page, "status": status, "statuses": Order.STATUSES})


class CategoryList(StaffMixin, ListView):
    model, template_name = Category, "manager/refs.html"
    extra_context = {"title": "Категории", "new_url": "category_new", "edit_url": "category_edit"}


class CategoryCreate(FormMixin, CreateView):
    model, form_class, title = Category, CategoryForm, "Новая категория"
    success_url, back = reverse_lazy("category_list"), "category_list"


class CategoryUpdate(FormMixin, UpdateView):
    model, form_class, title = Category, CategoryForm, "Редактирование категории"
    success_url, back = reverse_lazy("category_list"), "category_list"


class SupplierList(StaffMixin, ListView):
    model, template_name = Supplier, "manager/refs.html"
    extra_context = {"title": "Поставщики", "new_url": "supplier_new", "edit_url": "supplier_edit"}


class SupplierCreate(FormMixin, CreateView):
    model, form_class, title = Supplier, SupplierForm, "Новый поставщик"
    success_url, back = reverse_lazy("supplier_list"), "supplier_list"


class SupplierUpdate(FormMixin, UpdateView):
    model, form_class, title = Supplier, SupplierForm, "Редактирование поставщика"
    success_url, back = reverse_lazy("supplier_list"), "supplier_list"


@role_required(*STAFF)
def reports(request):
    sales = (Product.objects.filter(order_items__order__status__in=[Order.PENDING, Order.COMPLETED])
             .annotate(sold=Sum("order_items__quantity"),
                       income=Sum(F("order_items__quantity") * F("order_items__unit_price")))
             .order_by("-income")[:15])
    low = Product.objects.filter(stock__lte=settings.LOW_STOCK_LIMIT).select_related("category").order_by("stock")
    return render(request, "manager/reports.html", {"sales": sales, "low": low, "limit": settings.LOW_STOCK_LIMIT})


# ====================== администратор ======================
@role_required(Profile.ADMIN)
def admin_dashboard(request):
    roles = {r["profile__role"]: r["n"] for r in User.objects.values("profile__role").annotate(n=Count("id"))}
    total = Order.objects.exclude(status=Order.CANCELLED).aggregate(s=REVENUE)["s"] or Decimal(0)
    return render(request, "admin_panel/dashboard.html", {
        "customers": roles.get(Profile.CUSTOMER, 0), "managers": roles.get(Profile.MANAGER, 0),
        "admins": roles.get(Profile.ADMIN, 0), "products": Product.objects.count(),
        "orders": Order.objects.count(), "total": total,
        "latest_users": User.objects.select_related("profile").order_by("-date_joined")[:6]})


class AdminMixin(RoleMixin):
    roles = (Profile.ADMIN,)


class UserList(AdminMixin, ListView):
    template_name = "admin_panel/users.html"
    paginate_by = 20

    def get_queryset(self):
        qs = User.objects.select_related("profile").order_by("username")
        q, role = self.request.GET.get("q", "").strip(), self.request.GET.get("role", "")
        if q:
            qs = qs.filter(Q(username__icontains=q) | Q(first_name__icontains=q) | Q(email__icontains=q))
        if role in dict(Profile.ROLES):
            qs = qs.filter(profile__role=role)
        return qs

    def get_context_data(self, **kw):
        ctx = super().get_context_data(**kw)
        ctx.update(q=self.request.GET.get("q", ""), role_f=self.request.GET.get("role", ""),
                   roles=Profile.ROLES, qs=_qs(self.request))
        return ctx


class UserCreate(AdminMixin, CreateView):
    form_class, template_name = StaffUserForm, "shop/form.html"
    success_url = reverse_lazy("user_list")
    extra_context = {"title": "Новый пользователь", "back": "user_list"}

    def form_valid(self, form):
        messages.success(self.request, "Пользователь создан.")
        return super().form_valid(form)


class UserUpdate(AdminMixin, UpdateView):
    model, form_class, template_name = User, StaffUserForm, "shop/form.html"
    success_url = reverse_lazy("user_list")
    extra_context = {"title": "Редактирование пользователя", "back": "user_list"}

    def form_valid(self, form):
        if form.instance == self.request.user and (
                form.cleaned_data["role"] != Profile.ADMIN or not form.cleaned_data["is_active"]):
            form.add_error(None, "Нельзя снять роль администратора или отключить самого себя.")
            return self.form_invalid(form)
        messages.success(self.request, "Изменения сохранены.")
        return super().form_valid(form)
