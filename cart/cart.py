from decimal import Decimal

from django.conf import settings

from store.models import Product


class Cart:
    """Session-backed shopping cart."""

    def __init__(self, request):
        self.session = request.session
        cart = self.session.get(settings.CART_SESSION_ID)
        if not cart:
            cart = self.session[settings.CART_SESSION_ID] = {}
        self.cart = cart

    def add(self, product, quantity=1, override_quantity=False):
        product_id = str(product.id)
        if product_id not in self.cart:
            self.cart[product_id] = {'quantity': 0, 'price': str(product.price)}
        if override_quantity:
            self.cart[product_id]['quantity'] = max(0, quantity)
        else:
            self.cart[product_id]['quantity'] += max(0, quantity)
        if self.cart[product_id]['quantity'] <= 0:
            self.cart.pop(product_id, None)
        else:
            # Cap at available stock when adding/updating
            if product.stock > 0:
                self.cart[product_id]['quantity'] = min(
                    self.cart[product_id]['quantity'],
                    product.stock,
                )
        self.save()

    def remove(self, product):
        product_id = str(product.id)
        if product_id in self.cart:
            del self.cart[product_id]
            self.save()

    def save(self):
        self.session.modified = True

    def __iter__(self):
        product_ids = list(self.cart.keys())
        products = {
            str(p.id): p
            for p in Product.objects.filter(id__in=product_ids, is_active=True).select_related('category')
        }
        for product_id, raw_item in list(self.cart.items()):
            product = products.get(product_id)
            if product is None:
                continue
            price = product.price
            quantity = raw_item['quantity']
            yield {
                'product': product,
                'quantity': quantity,
                'price': price,
                'total_price': price * quantity,
            }

    def __len__(self):
        return sum(item['quantity'] for item in self.cart.values())

    def get_subtotal(self):
        return sum(
            (item['total_price'] for item in self),
            Decimal('0.00'),
        )

    def clear(self):
        if settings.CART_SESSION_ID in self.session:
            del self.session[settings.CART_SESSION_ID]
            self.save()
