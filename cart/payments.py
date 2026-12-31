from decimal import Decimal, ROUND_HALF_UP

import stripe
from django.conf import settings
from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from store.models import Product

from .models import Order

FREE_SHIPPING_THRESHOLD = Decimal('50.00')
FLAT_SHIPPING_RATE = Decimal('5.99')


def calculate_shipping(subtotal):
    if subtotal <= Decimal('0.00') or subtotal >= FREE_SHIPPING_THRESHOLD:
        return Decimal('0.00')
    return FLAT_SHIPPING_RATE


def decimal_to_cents(amount):
    return int((Decimal(amount) * Decimal('100')).quantize(Decimal('1'), rounding=ROUND_HALF_UP))


def is_stripe_configured():
    return bool(settings.STRIPE_SECRET_KEY)


def create_checkout_session(request, order):
    """Create a Stripe Checkout Session for an unpaid order and store its ID."""
    line_items = []
    for item in order.items.select_related('product'):
        line_items.append({
            'price_data': {
                'currency': settings.STRIPE_CURRENCY,
                'product_data': {
                    'name': item.product.title,
                },
                'unit_amount': decimal_to_cents(item.price),
            },
            'quantity': item.quantity,
        })

    if order.shipping_cost > Decimal('0.00'):
        line_items.append({
            'price_data': {
                'currency': settings.STRIPE_CURRENCY,
                'product_data': {
                    'name': 'Standard Shipping',
                },
                'unit_amount': decimal_to_cents(order.shipping_cost),
            },
            'quantity': 1,
        })

    success_url = request.build_absolute_uri(reverse('cart:payment_success')) + '?session_id={CHECKOUT_SESSION_ID}'
    cancel_url = request.build_absolute_uri(reverse('cart:payment_cancel')) + f'?order_id={order.id}'

    session = stripe.checkout.Session.create(
        api_key=settings.STRIPE_SECRET_KEY,
        mode='payment',
        payment_method_types=['card'],
        line_items=line_items,
        customer_email=order.email,
        client_reference_id=str(order.id),
        metadata={'order_id': str(order.id)},
        success_url=success_url,
        cancel_url=cancel_url,
    )

    order.stripe_checkout_session_id = session.id
    order.save(update_fields=['stripe_checkout_session_id', 'updated_at'])
    return session


def fulfill_paid_order(order_id, payment_intent_id='', checkout_session_id=''):
    """Idempotently mark an order paid and decrement stock exactly once."""
    with transaction.atomic():
        order = Order.objects.select_for_update().get(pk=order_id)
        if order.payment_status == 'paid':
            return order

        order.payment_status = 'paid'
        if order.status == 'pending':
            order.status = 'processing'
        if not order.paid_at:
            order.paid_at = timezone.now()
        if payment_intent_id:
            order.stripe_payment_intent_id = str(payment_intent_id)
        if checkout_session_id:
            order.stripe_checkout_session_id = str(checkout_session_id)

        if not order.stock_adjusted:
            for item in order.items.select_related('product'):
                product = Product.objects.select_for_update().get(pk=item.product_id)
                product.stock = max(0, product.stock - item.quantity)
                product.save(update_fields=['stock'])
            order.stock_adjusted = True

        order.save(update_fields=[
            'payment_status',
            'status',
            'paid_at',
            'stripe_payment_intent_id',
            'stripe_checkout_session_id',
            'stock_adjusted',
            'updated_at',
        ])
        return order


def mark_order_payment_failed(order_id):
    """Mark an unpaid order as failed (never overwrites a paid order)."""
    with transaction.atomic():
        order = Order.objects.select_for_update().filter(pk=order_id).first()
        if order and order.payment_status != 'paid':
            order.payment_status = 'failed'
            order.save(update_fields=['payment_status', 'updated_at'])
        return order
