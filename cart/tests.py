from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from store.models import Category, Product

from .models import Order


class CartAndCheckoutTest(TestCase):
    def setUp(self):
        self.cat = Category.objects.create(name='Books', slug='books')
        self.product = Product.objects.create(
            category=self.cat,
            title='Web Architecture Handbook',
            slug='web-architecture-handbook',
            description='Deep dive into web systems.',
            price=Decimal('30.00'),
            stock=5,
        )

    def test_add_update_remove_cart(self):
        resp = self.client.post(
            reverse('cart:add', args=[self.product.id]),
            {'quantity': 2},
        )
        self.assertRedirects(resp, reverse('cart:detail'))

        detail = self.client.get(reverse('cart:detail'))
        self.assertContains(detail, 'Web Architecture Handbook')
        self.assertContains(detail, '$60.00')

        self.client.post(reverse('cart:update', args=[self.product.id]), {'quantity': 1})
        detail = self.client.get(reverse('cart:detail'))
        self.assertContains(detail, '$30.00')
        # Below $50 threshold incurs $5.99 shipping
        self.assertContains(detail, '$35.99')

        self.client.post(reverse('cart:remove', args=[self.product.id]))
        detail = self.client.get(reverse('cart:detail'))
        self.assertContains(detail, 'Your Amy Cart is empty')

    def test_checkout_creates_order_and_decrements_stock(self):
        self.client.post(reverse('cart:add', args=[self.product.id]), {'quantity': 2})
        resp = self.client.post(
            reverse('cart:checkout'),
            {
                'full_name': 'Jane Doe',
                'email': 'jane@example.com',
                'address': '100 Main St',
                'city': 'Seattle',
                'state': 'WA',
                'postal_code': '98101',
            },
        )
        order = Order.objects.get()
        self.assertRedirects(resp, reverse('cart:order_success', args=[order.id]))
        self.assertEqual(order.total_amount, Decimal('60.00'))
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 3)
