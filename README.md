# Спорт-Маркет — Django-приложение

Магазин спорттоваров с тремя «окнами»: **покупатель**, **менеджер**, **администратор**.
По умолчанию работает на SQLite — ничего дополнительно ставить не нужно.

## Запуск (Windows / macOS / Linux)

```bash
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # macOS / Linux
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo     # демо-данные: 25 товаров, пользователи, заказы
python manage.py runserver
```

Откройте http://127.0.0.1:8000/

## Тестовые входы

| Роль | Логин | Пароль | Куда попадает |
|---|---|---|---|
| Администратор | `admin` | `admin12345` | `/panel/` |
| Менеджер | `manager` | `manager12345` | `/manager/` |
| Покупатель | `customer` | `customer12345` | каталог `/` |

Новые покупатели регистрируются сами на `/register/`.

## Что умеет каждая роль

**Покупатель:** каталог с поиском, фильтром по категории, сортировкой и страницами; карточка товара; корзина;
оформление заказа (остаток списывается сам); «Мои заказы»; отмена заказа в обработке (товар возвращается на склад); профиль.

**Менеджер:** обзор (новые заказы, что заканчивается, выручка); товары (добавить, изменить, скрыть/показать, поиск, фильтры);
заказы (фильтр по статусу, «выполнен» / «отменить»); категории; поставщики; отчёты (продажи по товарам, малые остатки).

**Администратор:** всё, что у менеджера, плюс управление пользователями: создать, сменить роль, сбросить пароль,
отключить аккаунт; сводка по магазину; служебная админка Django `/django-admin/`.

## Как это соответствует вашей БД

Модели повторяют таблицы: `Category`, `Supplier`, `Product` (цена, остаток, `is_active`), `Order` (`pending/completed/cancelled`),
`OrderItem` (цена на момент покупки), `Profile` (роль вместо `AppUsers`). Покупатели и сотрудники — пользователи Django.
Логика триггера и `sp_CreateOrder` — в `shop/services.py`: заказ создаётся в транзакции, при нехватке товара откатывается целиком.
Права проверяются на сервере (декоратор `role_required`, `RoleMixin`), поэтому ссылку вручную подставить не получится — будет страница 403.

## Подключение SQL Server (по желанию)

Django создаёт собственные таблицы (`shop_product` и т. д.), а не использует готовые `dbo.Products`, поэтому лучше брать **новую пустую** базу.

```bash
pip install mssql-django pyodbc
set DB_ENGINE=mssql
set DB_NAME=SportsStoreDB_Django
set DB_HOST=localhost
set DB_USER=sa
set DB_PASSWORD=ваш_пароль
python manage.py migrate
python manage.py seed_demo
```
(на macOS/Linux вместо `set` — `export`). Нужен ODBC Driver 17/18 for SQL Server; для 18-го задайте `DB_DRIVER="ODBC Driver 18 for SQL Server"`.

## Тесты

```bash
python manage.py test shop
```

## Структура

```
shop/models.py      модели          shop/services.py   корзина и заказы
shop/views.py       страницы        shop/decorators.py проверка ролей
shop/forms.py       формы           shop/templates/    шаблоны (shop, manager, admin_panel)
shop/management/commands/seed_demo.py   демо-данные
```
