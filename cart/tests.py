from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

import stripe
from django.test import TestCase, override_settings
from django.urls import reverse

from store.models import Category, Product

from .models import Order

TEST_STRIPE_SETTINGS = {
    'STRIPE_SECRET_KEY': 'sk_test_fake_key',
    'STRIPE_PUBLISHABLE_KEY': 'pk_test_fake_key',
    'STRIPE_WEBHOOK_SECRET': 'whsec_test_secret',
    'STRIPE_CURRENCY': 'usd',
}

VALID_SHIPPING = {
    'full_name': 'Jane Doe',
    'email': 'jane@example.com',
    'address': '100 Main St',
    'city': 'Seattle',
    'state': 'WA',
    'postal_code': '98101',
}


class CartAndPaymentTest(TestCase):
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

    @override_settings(STRIPE_SECRET_KEY='')
    def test_checkout_without_stripe_key_shows_error(self):
        self.client.post(reverse('cart:add', args=[self.product.id]), {'quantity': 1})
        resp = self.client.post(reverse('cart:checkout'), VALID_SHIPPING)
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'STRIPE_SECRET_KEY')
        self.assertEqual(Order.objects.count(), 0)

    @override_settings(**TEST_STRIPE_SETTINGS)
    @patch('cart.payments.stripe.checkout.Session.create')
    def test_checkout_creates_unpaid_order_and_redirects_to_stripe(self, mock_create):
        mock_create.return_value = SimpleNamespace(
            id='cs_test_123',
            url='https://checkout.stripe.com/c/pay/cs_test_123',
        )

        # Quantity 1 -> $30.00 + $5.99 shipping = $35.99
        self.client.post(reverse('cart:add', args=[self.product.id]), {'quantity': 1})
        resp = self.client.post(reverse('cart:checkout'), VALID_SHIPPING)

        self.assertEqual(resp.status_code, 302)
        self.assertEqual(resp.url, 'https://checkout.stripe.com/c/pay/cs_test_123')

        order = Order.objects.get()
        self.assertEqual(order.payment_status, 'unpaid')
        self.assertEqual(order.status, 'pending')
        self.assertEqual(order.shipping_cost, Decimal('5.99'))
        self.assertEqual(order.total_amount, Decimal('35.99'))
        self.assertEqual(order.stripe_checkout_session_id, 'cs_test_123')
        self.assertFalse(order.stock_adjusted)

        # Stock is NOT decremented until payment is confirmed
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 5)

        # Verify Stripe received product line item + shipping line item in cents
        kwargs = mock_create.call_args.kwargs
        self.assertEqual(len(kwargs['line_items']), 2)
        self.assertEqual(kwargs['line_items'][0]['price_data']['unit_amount'], 3000)
        self.assertEqual(kwargs['line_items'][1]['price_data']['unit_amount'], 599)

    @override_settings(**TEST_STRIPE_SETTINGS)
    def test_checkout_all_out_of_stock_does_not_create_order(self):
        self.client.post(reverse('cart:add', args=[self.product.id]), {'quantity': 1})
        self.product.stock = 0
        self.product.save()

        resp = self.client.post(reverse('cart:checkout'), VALID_SHIPPING)
        self.assertRedirects(resp, reverse('cart:detail'))
        self.assertEqual(Order.objects.count(), 0)

    @override_settings(**TEST_STRIPE_SETTINGS)
    @patch('cart.payments.stripe.checkout.Session.create')
    def test_checkout_partial_stock_warns_user(self, mock_create):
        mock_create.return_value = SimpleNamespace(
            id='cs_test_partial',
            url='https://checkout.stripe.com/c/pay/cs_test_partial',
        )
        self.client.post(reverse('cart:add', args=[self.product.id]), {'quantity': 3})
        self.product.stock = 1
        self.product.save()

        resp = self.client.post(reverse('cart:checkout'), VALID_SHIPPING, follow=False)
        self.assertEqual(resp.status_code, 302)
        order = Order.objects.get()
        self.assertEqual(order.items.get().quantity, 1)
        self.assertEqual(order.total_amount, Decimal('35.99'))
        msgs = [str(m) for m in resp.wsgi_request._messages]
        self.assertTrue(any('reduced from 3 to 1' in m for m in msgs))

    @override_settings(**TEST_STRIPE_SETTINGS)
    @patch('cart.views.stripe.checkout.Session.retrieve')
    @patch('cart.payments.stripe.checkout.Session.create')
    def test_payment_success_fulfills_order_and_clears_cart(self, mock_create, mock_retrieve):
        mock_create.return_value = SimpleNamespace(
            id='cs_test_paid',
            url='https://checkout.stripe.com/c/pay/cs_test_paid',
        )
        self.client.post(reverse('cart:add', args=[self.product.id]), {'quantity': 2})
        self.client.post(reverse('cart:checkout'), VALID_SHIPPING)
        order = Order.objects.get()

        mock_retrieve.return_value = {
            'id': 'cs_test_paid',
            'payment_status': 'paid',
            'payment_intent': 'pi_test_999',
            'metadata': {'order_id': str(order.id)},
        }

        resp = self.client.get(reverse('cart:payment_success'), {'session_id': 'cs_test_paid'})
        self.assertRedirects(resp, reverse('cart:order_success', args=[order.id]))

        order.refresh_from_db()
        self.assertEqual(order.payment_status, 'paid')
        self.assertEqual(order.status, 'processing')
        self.assertEqual(order.stripe_payment_intent_id, 'pi_test_999')
        self.assertIsNotNone(order.paid_at)
        self.assertTrue(order.stock_adjusted)

        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 3)

        # Cart is cleared after payment confirmation
        detail = self.client.get(reverse('cart:detail'))
        self.assertContains(detail, 'Your Amy Cart is empty')

    @override_settings(**TEST_STRIPE_SETTINGS)
    @patch('cart.views.stripe.Webhook.construct_event')
    @patch('cart.payments.stripe.checkout.Session.create')
    def test_webhook_fulfills_order_idempotently(self, mock_create, mock_construct):
        mock_create.return_value = SimpleNamespace(
            id='cs_test_hook',
            url='https://checkout.stripe.com/c/pay/cs_test_hook',
        )
        self.client.post(reverse('cart:add', args=[self.product.id]), {'quantity': 2})
        self.client.post(reverse('cart:checkout'), VALID_SHIPPING)
        order = Order.objects.get()

        mock_construct.return_value = {
            'type': 'checkout.session.completed',
            'data': {
                'object': {
                    'id': 'cs_test_hook',
                    'payment_status': 'paid',
                    'payment_intent': 'pi_hook_123',
                    'metadata': {'order_id': str(order.id)},
                },
            },
        }

        url = reverse('cart:stripe_webhook')
        resp1 = self.client.post(url, data='{}', content_type='application/json', HTTP_STRIPE_SIGNATURE='sig')
        resp2 = self.client.post(url, data='{}', content_type='application/json', HTTP_STRIPE_SIGNATURE='sig')
        self.assertEqual(resp1.status_code, 200)
        self.assertEqual(resp2.status_code, 200)

        order.refresh_from_db()
        self.assertEqual(order.payment_status, 'paid')
        self.product.refresh_from_db()
        # Decremented ONLY once despite duplicate webhook delivery
        self.assertEqual(self.product.stock, 3)

    @override_settings(**TEST_STRIPE_SETTINGS)
    @patch('cart.views.stripe.Webhook.construct_event')
    def test_webhook_rejects_invalid_signature(self, mock_construct):
        mock_construct.side_effect = stripe.SignatureVerificationError('bad sig', 'sig')
        resp = self.client.post(
            reverse('cart:stripe_webhook'),
            data='{}',
            content_type='application/json',
            HTTP_STRIPE_SIGNATURE='bad',
        )
        self.assertEqual(resp.status_code, 400)

    @override_settings(**TEST_STRIPE_SETTINGS)
    @patch('cart.views.stripe.Webhook.construct_event')
    @patch('cart.payments.stripe.checkout.Session.create')
    def test_cancel_and_retry_payment_and_expired_webhook(self, mock_create, mock_construct):
        mock_create.side_effect = [
            SimpleNamespace(id='cs_1', url='https://checkout.stripe.com/c/pay/cs_1'),
            SimpleNamespace(id='cs_2', url='https://checkout.stripe.com/c/pay/cs_2'),
        ]
        self.client.post(reverse('cart:add', args=[self.product.id]), {'quantity': 1})
        self.client.post(reverse('cart:checkout'), VALID_SHIPPING)
        order = Order.objects.get()

        cancel_resp = self.client.get(reverse('cart:payment_cancel'), {'order_id': order.id})
        self.assertEqual(cancel_resp.status_code, 200)
        self.assertContains(cancel_resp, 'Retry Payment')

        mock_construct.return_value = {
            'type': 'checkout.session.expired',
            'data': {'object': {'id': 'cs_1', 'metadata': {'order_id': str(order.id)}}},
        }
        self.client.post(
            reverse('cart:stripe_webhook'),
            data='{}',
            content_type='application/json',
            HTTP_STRIPE_SIGNATURE='sig',
        )
        order.refresh_from_db()
        self.assertEqual(order.payment_status, 'failed')

        retry_resp = self.client.post(reverse('cart:retry_payment', args=[order.id]))
        self.assertEqual(retry_resp.status_code, 302)
        self.assertEqual(retry_resp.url, 'https://checkout.stripe.com/c/pay/cs_2')
        order.refresh_from_db()
        self.assertEqual(order.payment_status, 'unpaid')
        self.assertEqual(order.stripe_checkout_session_id, 'cs_2')
