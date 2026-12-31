# Amy — Django E-Commerce Skeleton

An Amazon-inspired e-commerce website skeleton built with **Django 4.2** and **SQLite**.

## Features Included

- **Storefront & Catalog (`store`)**
  - Home page with hero banner, category grid, deals section, and featured products
  - Product listing with category filtering, keyword search, and sorting (featured, price, rating, newest)
  - Product detail page with stock status, pricing/discounts, related items, and authenticated customer reviews
  - Idempotent sample data loader (`seed_store`) with 6 categories, 12 products, and sample reviews
- **Shopping Cart & Checkout (`cart`)**
  - Session-backed cart with add, quantity update, and delete actions
  - Live cart item count badge in the header via context processor
  - Demo checkout flow that records `Order` and `OrderItem` rows and decrements inventory atomically
- **Accounts (`accounts`)**
  - Registration, sign in, sign out (POST form with CSRF), and profile page showing order history
- **Admin Panel (`/admin/`)**
  - Manage categories, products, reviews, and orders with inline order items

## Quick Start

```bash
# 1. Activate the virtual environment
source .venv/bin/activate

# 2. (If setting up fresh) Install dependencies
pip install -r requirements.txt

# 3. Apply migrations and load sample data
python manage.py migrate
python manage.py seed_store

# 4. (Optional) Create an admin superuser
python manage.py createsuperuser

# 5. Run the development server
python manage.py runserver
```

Visit `http://127.0.0.1:8000/`.

- Demo shopper account (created by `seed_store`): `demo` / `demo12345`

## Project Structure

```
amy/
├── amy_store/     # Django project settings and root URLs
├── store/         # Categories, products, search, reviews, seed command
├── cart/          # Session cart helper, orders, checkout flow
├── accounts/      # Auth forms, views, and order history profile
├── templates/     # Amazon-inspired HTML templates
└── static/        # Stylesheet and local SVG category/product artwork
```
