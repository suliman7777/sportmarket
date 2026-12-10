"""Бизнес-логика заказов (аналог триггера и процедуры sp_CreateOrder из SQL Server)."""
from django.db import transaction

from .models import Order, OrderItem, Product


class OrderError(Exception):
    pass


# ---------- корзина (хранится в сессии: {id товара: количество}) ----------
def get_cart(request):
    return request.session.setdefault("cart", {})


def cart_lines(request):
    """Возвращает (список строк корзины, общая сумма)."""
    cart = get_cart(request)
    products = Product.objects.filter(pk__in=[int(k) for k in cart], is_active=True)
    lines, total = [], 0
    for p in products:
        qty = min(cart[str(p.pk)], p.stock) if p.stock else 0
        lines.append({"product": p, "qty": qty, "subtotal": qty * p.price, "ok": qty > 0})
        total += qty * p.price
    return lines, total


def cart_count(request):
    return sum(request.session.get("cart", {}).values())


# ---------- заказы ----------
@transaction.atomic
def create_order(user, cart):
    """Создаёт заказ и списывает остатки. Если товара не хватает — откат всего заказа."""
    if not cart:
        raise OrderError("Корзина пуста.")
    products = {p.pk: p for p in Product.objects.select_for_update()
                .filter(pk__in=[int(k) for k in cart], is_active=True)}
    order = Order.objects.create(customer=user, address=user.profile.address)
    for key, qty in cart.items():
        product = products.get(int(key))
        if product is None:
            raise OrderError("Один из товаров больше недоступен.")
        if qty > product.stock:
            raise OrderError(f"Товара «{product.name}» осталось только {product.stock} шт.")
        OrderItem.objects.create(order=order, product=product, quantity=qty, unit_price=product.price)
        product.stock -= qty
        product.save(update_fields=["stock"])
    return order


@transaction.atomic
def cancel_order(order):
    """Отмена заказа возвращает товар на склад."""
    if order.status == Order.CANCELLED:
        return
    if order.status == Order.COMPLETED:
        raise OrderError("Выполненный заказ отменить нельзя.")
    for item in order.items.select_related("product"):
        item.product.stock += item.quantity
        item.product.save(update_fields=["stock"])
    order.status = Order.CANCELLED
    order.save(update_fields=["status"])


def complete_order(order, employee):
    if order.status != Order.PENDING:
        raise OrderError("Выполнить можно только заказ в обработке.")
    order.status = Order.COMPLETED
    order.employee = employee
    order.save(update_fields=["status", "employee"])
