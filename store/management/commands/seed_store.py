from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils.text import slugify

from store.models import Category, Product, Review

CATEGORIES = [
    {
        'name': 'Electronics',
        'description': 'Headphones, laptops, smart home gear, and everyday tech.',
        'image_static': 'img/products/electronics.svg',
    },
    {
        'name': 'Books',
        'description': 'Bestselling fiction, software engineering, and non-fiction reads.',
        'image_static': 'img/products/books.svg',
    },
    {
        'name': 'Home & Kitchen',
        'description': 'Appliances, cookware, and essentials to upgrade every room.',
        'image_static': 'img/products/home.svg',
    },
    {
        'name': 'Fashion',
        'description': 'Comfortable everyday apparel, footwear, and travel accessories.',
        'image_static': 'img/products/fashion.svg',
    },
    {
        'name': 'Sports & Outdoors',
        'description': 'Fitness gear, water bottles, backpacks, and trail equipment.',
        'image_static': 'img/products/sports.svg',
    },
    {
        'name': 'Toys & Games',
        'description': 'Board games, building kits, and gifts for all ages.',
        'image_static': 'img/products/toys.svg',
    },
]

PRODUCTS = [
    {
        'category': 'Electronics',
        'title': 'AeroSound Noise-Cancelling Wireless Headphones',
        'description': (
            'Over-ear Bluetooth 5.3 headphones with adaptive active noise cancellation, '
            '40-hour battery life, plush memory-foam cushions, and multipoint pairing.'
        ),
        'price': Decimal('149.99'),
        'original_price': Decimal('219.99'),
        'stock': 28,
        'image_static': 'img/products/electronics.svg',
        'is_featured': True,
    },
    {
        'category': 'Electronics',
        'title': 'PulseView 27-Inch 4K IPS Monitor',
        'description': (
            'Ultra-sharp 3840x2160 display with 99% sRGB coverage, USB-C 65W charging, '
            'slim bezels, and an ergonomic height-adjustable stand.'
        ),
        'price': Decimal('289.00'),
        'original_price': Decimal('349.00'),
        'stock': 14,
        'image_static': 'img/products/electronics.svg',
        'is_featured': True,
    },
    {
        'category': 'Electronics',
        'title': 'KeyCraft Compact Mechanical Keyboard',
        'description': (
            'Hot-swappable 75% wireless keyboard with tactile switches, PBT keycaps, '
            'and customizable warm-white backlighting for Mac and Windows.'
        ),
        'price': Decimal('79.95'),
        'original_price': None,
        'stock': 42,
        'image_static': 'img/products/electronics.svg',
        'is_featured': False,
    },
    {
        'category': 'Books',
        'title': 'Designing Clean Web Systems (Paperback)',
        'description': (
            'A practical field guide covering APIs, relational data modeling, caching, '
            'and operational reliability with real-world architecture walkthroughs.'
        ),
        'price': Decimal('34.50'),
        'original_price': Decimal('44.99'),
        'stock': 65,
        'image_static': 'img/products/books.svg',
        'is_featured': True,
    },
    {
        'category': 'Books',
        'title': 'The Quiet Harbor: A Novel',
        'description': (
            'An atmospheric story of coastal friendship, resilience, and rediscovery '
            'set across two unforgettable summers.'
        ),
        'price': Decimal('16.99'),
        'original_price': None,
        'stock': 90,
        'image_static': 'img/products/books.svg',
        'is_featured': False,
    },
    {
        'category': 'Home & Kitchen',
        'title': 'BrewMaster Precision Pour-Over Kettle',
        'description': (
            'Matte stainless steel gooseneck electric kettle with variable temperature '
            'control (104-212°F), built-in stopwatch, and 60-minute hold mode.'
        ),
        'price': Decimal('64.99'),
        'original_price': Decimal('89.99'),
        'stock': 31,
        'image_static': 'img/products/home.svg',
        'is_featured': True,
    },
    {
        'category': 'Home & Kitchen',
        'title': 'LinenCloud 4-Piece Cotton Sheet Set (Queen)',
        'description': (
            'Breathable long-staple percale weave sheets that stay crisp and cool '
            'all night. Deep 16-inch pockets fit modern mattresses easily.'
        ),
        'price': Decimal('54.00'),
        'original_price': None,
        'stock': 22,
        'image_static': 'img/products/home.svg',
        'is_featured': False,
    },
    {
        'category': 'Fashion',
        'title': 'TrailLite Water-Resistant Commuter Backpack',
        'description': (
            'Minimalist 22L everyday backpack with a padded 16-inch laptop sleeve, '
            'hidden passport pocket, and breathable back panel.'
        ),
        'price': Decimal('59.99'),
        'original_price': Decimal('79.99'),
        'stock': 37,
        'image_static': 'img/products/fashion.svg',
        'is_featured': True,
    },
    {
        'category': 'Fashion',
        'title': 'Essential Heavyweight Fleece Crewneck',
        'description': (
            'Soft brushed cotton-blend sweatshirt cut in a relaxed unisex fit with '
            'reinforced ribbed cuffs and collar.'
        ),
        'price': Decimal('38.00'),
        'original_price': None,
        'stock': 54,
        'image_static': 'img/products/fashion.svg',
        'is_featured': False,
    },
    {
        'category': 'Sports & Outdoors',
        'title': 'Summit Insulated Stainless Water Bottle (32 oz)',
        'description': (
            'Double-wall vacuum insulation keeps drinks ice cold for 24 hours or '
            'piping hot for 12 hours. Leak-proof wide-mouth chug cap included.'
        ),
        'price': Decimal('27.95'),
        'original_price': Decimal('34.95'),
        'stock': 80,
        'image_static': 'img/products/sports.svg',
        'is_featured': True,
    },
    {
        'category': 'Sports & Outdoors',
        'title': 'CoreBalance Non-Slip Yoga Mat (6mm)',
        'description': (
            'High-density eco-friendly TPE cushioning with subtle alignment markers '
            'and a lightweight carrying strap.'
        ),
        'price': Decimal('29.99'),
        'original_price': None,
        'stock': 45,
        'image_static': 'img/products/sports.svg',
        'is_featured': False,
    },
    {
        'category': 'Toys & Games',
        'title': 'Starfall Architects Strategy Board Game',
        'description': (
            'Award-winning tabletop strategy game for 2-4 players. Draft celestial '
            'blueprints, manage resources, and build the grandest observatory.'
        ),
        'price': Decimal('42.00'),
        'original_price': Decimal('52.00'),
        'stock': 19,
        'image_static': 'img/products/toys.svg',
        'is_featured': True,
    },
]

SAMPLE_REVIEWS = [
    (
        'AeroSound Noise-Cancelling Wireless Headphones',
        5,
        'Outstanding sound and battery life',
        'Wore these on two long flights and the ANC made the cabin practically silent. Super comfortable too.',
    ),
    (
        'BrewMaster Precision Pour-Over Kettle',
        5,
        'Consistent pour every morning',
        'Heats up quickly and holds temperature right on the dot. The gooseneck spout gives great control.',
    ),
    (
        'Designing Clean Web Systems (Paperback)',
        4,
        'Clear, pragmatic reference',
        'Concise chapters with realistic examples rather than fluff. Great desk companion for backend engineers.',
    ),
    (
        'Starfall Architects Strategy Board Game',
        5,
        'Instant game-night favorite',
        'Easy to teach in 10 minutes but offers tons of replayability for both casual and experienced players.',
    ),
]


class Command(BaseCommand):
    help = 'Seed sample categories, products, a demo reviewer account, and sample reviews.'

    def handle(self, *args, **options):
        category_map = {}
        created_cats = 0
        for data in CATEGORIES:
            cat, created = Category.objects.get_or_create(
                slug=slugify(data['name']),
                defaults={
                    'name': data['name'],
                    'description': data['description'],
                    'image_static': data['image_static'],
                },
            )
            category_map[data['name']] = cat
            if created:
                created_cats += 1

        created_products = 0
        product_map = {}
        for data in PRODUCTS:
            product, created = Product.objects.get_or_create(
                slug=slugify(data['title']),
                defaults={
                    'category': category_map[data['category']],
                    'title': data['title'],
                    'description': data['description'],
                    'price': data['price'],
                    'original_price': data['original_price'],
                    'stock': data['stock'],
                    'image_static': data['image_static'],
                    'is_featured': data['is_featured'],
                    'is_active': True,
                },
            )
            product_map[data['title']] = product
            if created:
                created_products += 1

        User = get_user_model()
        demo_user, user_created = User.objects.get_or_create(
            username='demo',
            defaults={
                'email': 'demo@amy.local',
                'first_name': 'Alex',
                'last_name': 'Shopper',
            },
        )
        if user_created:
            demo_user.set_password('demo12345')
            demo_user.save()

        created_reviews = 0
        for title, rating, review_title, body in SAMPLE_REVIEWS:
            product = product_map.get(title)
            if product:
                _, created = Review.objects.get_or_create(
                    product=product,
                    user=demo_user,
                    defaults={
                        'rating': rating,
                        'title': review_title,
                        'body': body,
                    },
                )
                if created:
                    created_reviews += 1

        self.stdout.write(
            self.style.SUCCESS(
                f'Seed complete: {created_cats} categories, {created_products} products, '
                f'{created_reviews} reviews added.'
            )
        )
