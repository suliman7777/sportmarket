import random
from datetime import timedelta

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.utils import timezone

from shop import services
from shop.models import Category, Order, Product, Profile, Supplier

CATS = {
    "Фитнес": [("Гантели 5 кг, пара", 8500, 30), ("Гантели 10 кг, пара", 14500, 20), ("Коврик для йоги", 6900, 40),
               ("Скакалка скоростная", 2500, 60), ("Фитбол 65 см", 7200, 15)],
    "Футбол": [("Футбольный мяч, размер 5", 11900, 25), ("Бутсы детские", 18500, 12), ("Щитки футбольные", 4900, 35),
               ("Перчатки вратарские", 9800, 4)],
    "Бег": [("Кроссовки беговые", 32900, 18), ("Спортивные носки, 3 пары", 3200, 80), ("Пояс для бега", 4500, 22),
            ("Беговая футболка", 7800, 3)],
    "Велоспорт": [("Велошлем взрослый", 15900, 14), ("Велоперчатки", 5400, 28), ("Фляга велосипедная", 2100, 50),
                  ("Насос ручной", 3900, 0)],
    "Плавание": [("Очки для плавания", 6200, 33), ("Шапочка силиконовая", 2300, 45), ("Плавки мужские", 8700, 16)],
    "Туризм": [("Рюкзак 40 л", 27900, 10), ("Спальный мешок", 24500, 8), ("Термос 1 л", 9600, 27), ("Палатка 3-местная", 58000, 5)],
}
SUPPLIERS = [("СпортОпт", "+7 701 111 22 33", "opt@sportopt.kz"), ("Атлет Трейд", "+7 777 222 33 44", "sales@atlet.kz"),
             ("ТурЭкспресс", "+7 705 333 44 55", "info@turexpress.kz")]
USERS = [("admin", "admin12345", "Администратор", "admin"), ("manager", "manager12345", "Алия (менеджер)", "manager"),
         ("customer", "customer12345", "Данияр", "customer")]
EXTRA = ["Айгерим", "Тимур", "Мадина", "Руслан", "Камила", "Ерлан", "Динара", "Арман"]


class Command(BaseCommand):
    help = "Создаёт демо-данные: товары, пользователей всех ролей и заказы."

    def handle(self, *args, **opts):
        random.seed(7)
        sups = [Supplier.objects.get_or_create(name=n, defaults={"phone": p, "email": e})[0] for n, p, e in SUPPLIERS]
        for cat, items in CATS.items():
            c, _ = Category.objects.get_or_create(name=cat)
            for name, price, stock in items:
                Product.objects.get_or_create(name=name, defaults={
                    "category": c, "price": price, "stock": stock, "supplier": random.choice(sups),
                    "description": f"{name}. Категория: {cat}. Надёжный товар для регулярных тренировок."})
        for login, pwd, name, role in USERS:
            u, created = User.objects.get_or_create(username=login, defaults={"first_name": name, "email": f"{login}@sport.kz"})
            if created:
                u.set_password(pwd)
            u.is_staff = u.is_superuser = role == "admin"
            u.save()
            u.profile.role = role
            u.profile.address = "г. Алматы, ул. Абая, 10" if role == "customer" else ""
            u.profile.save()
        customers = [User.objects.get(username="customer")]
        for i, n in enumerate(EXTRA, 1):
            u, created = User.objects.get_or_create(username=f"buyer{i}", defaults={"first_name": n, "email": f"buyer{i}@mail.kz"})
            if created:
                u.set_password("buyer12345")
                u.save()
            u.profile.address = f"г. Алматы, мкр. {i}"
            u.profile.save()
            customers.append(u)
        if not Order.objects.exists():
            manager = User.objects.get(username="manager")
            for _ in range(25):
                prods = list(Product.objects.filter(stock__gt=3))
                cart = {str(p.pk): random.randint(1, 2) for p in random.sample(prods, random.randint(1, 3))}
                order = services.create_order(random.choice(customers), cart)
                Order.objects.filter(pk=order.pk).update(created=timezone.now() - timedelta(days=random.randint(0, 60)))
                r = random.random()
                if r < .55:
                    services.complete_order(order, manager)
                elif r < .7:
                    services.cancel_order(order)
        self.stdout.write(self.style.SUCCESS("Готово. Вход: admin / admin12345, manager / manager12345, customer / customer12345"))
