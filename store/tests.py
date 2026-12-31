from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Category, Product, Review


class StoreViewsTest(TestCase):
    def setUp(self):
        self.cat = Category.objects.create(name='Electronics', slug='electronics')
        self.product = Product.objects.create(
            category=self.cat,
            title='Studio Headphones',
            slug='studio-headphones',
            description='Crisp sound for studio and travel.',
            price=Decimal('99.00'),
            original_price=Decimal('129.00'),
            stock=10,
            is_featured=True,
        )
        self.user = get_user_model().objects.create_user(
            username='reviewer',
            password='password123',
        )

    def test_home_renders_featured_and_categories(self):
        resp = self.client.get(reverse('store:home'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Studio Headphones')
        self.assertContains(resp, 'Electronics')

    def test_search_and_category_filter(self):
        resp = self.client.get(reverse('store:product_list'), {'q': 'Studio'})
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Studio Headphones')

        miss = self.client.get(reverse('store:product_list'), {'q': 'Nonexistent'})
        self.assertContains(miss, 'No matching products found')

    def test_authenticated_user_can_post_review(self):
        self.client.force_login(self.user)
        resp = self.client.post(
            self.product.get_absolute_url(),
            {'rating': '5', 'title': 'Awesome', 'body': 'Super clean audio.'},
        )
        self.assertRedirects(resp, self.product.get_absolute_url())
        self.assertEqual(Review.objects.filter(product=self.product).count(), 1)
        self.assertEqual(self.product.average_rating, 5.0)
