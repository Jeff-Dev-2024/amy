from decimal import Decimal

import stripe
from django.conf import settings
from django.contrib import messages
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from store.models import Product

from .cart import Cart
from .forms import CheckoutForm
from .models import Order, OrderItem
from .payments import (
    calculate_shipping,
    create_checkout_session,
    fulfill_paid_order,
    is_stripe_configured,
    mark_order_payment_failed,
)


def _can_view_order(request, order):
    is_owner = request.user.is_authenticated and order.user_id == request.user.id
    is_recent_session_order = request.session.get('last_order_id') == order.id
    return is_owner or is_recent_session_order or (request.user.is_authenticated and request.user.is_staff)


def cart_detail(request):
    cart = Cart(request)
    items = list(cart)
    subtotal = sum((item['total_price'] for item in items), Decimal('0.00'))
    shipping = calculate_shipping(subtotal)
    return render(request, 'cart/detail.html', {
        'cart_items': items,
        'subtotal': subtotal,
        'shipping': shipping,
        'total': subtotal + shipping,
    })


@require_POST
def cart_add(request, product_id):
    cart = Cart(request)
    product = get_object_or_404(Product, id=product_id, is_active=True)
    if not product.in_stock:
        messages.error(request, f'{product.title} is currently out of stock.')
        return redirect(product.get_absolute_url())
    try:
        quantity = int(request.POST.get('quantity', 1))
    except (TypeError, ValueError):
        quantity = 1
    quantity = max(1, min(quantity, product.stock))
    cart.add(product=product, quantity=quantity)
    messages.success(request, f'Added {quantity} x "{product.title}" to your cart.')
    next_url = request.POST.get('next')
    if next_url and next_url.startswith('/'):
        return redirect(next_url)
    return redirect('cart:detail')


@require_POST
def cart_update(request, product_id):
    cart = Cart(request)
    product = get_object_or_404(Product, id=product_id, is_active=True)
    try:
        quantity = int(request.POST.get('quantity', 1))
    except (TypeError, ValueError):
        quantity = 1
    if quantity <= 0:
        cart.remove(product)
        messages.info(request, f'Removed "{product.title}" from your cart.')
    else:
        cart.add(product=product, quantity=quantity, override_quantity=True)
        messages.success(request, f'Updated quantity for "{product.title}".')
    return redirect('cart:detail')


@require_POST
def cart_remove(request, product_id):
    cart = Cart(request)
    product = get_object_or_404(Product, id=product_id)
    cart.remove(product)
    messages.info(request, f'Removed "{product.title}" from your cart.')
    return redirect('cart:detail')


def checkout(request):
    cart = Cart(request)
    items = list(cart)
    if not items:
        messages.info(request, 'Your cart is empty. Add items before checking out.')
        return redirect('store:product_list')

    subtotal = sum((item['total_price'] for item in items), Decimal('0.00'))
    shipping = calculate_shipping(subtotal)
    total = subtotal + shipping
    stripe_ready = is_stripe_configured()

    initial = {}
    if request.user.is_authenticated:
        initial = {
            'full_name': request.user.get_full_name() or request.user.username,
            'email': request.user.email,
        }

    if request.method == 'POST':
        form = CheckoutForm(request.POST)
        if not stripe_ready:
            messages.error(
                request,
                'Stripe is not configured yet. Set STRIPE_SECRET_KEY in your environment to accept payments.',
            )
        elif form.is_valid():
            line_specs = []
            stock_warnings = []
            actual_subtotal = Decimal('0.00')

            with transaction.atomic():
                for item in items:
                    product = Product.objects.select_for_update().get(pk=item['product'].pk)
                    if product.stock <= 0:
                        stock_warnings.append(f'"{product.title}" is out of stock and was skipped.')
                        continue
                    qty = min(item['quantity'], product.stock)
                    if qty < item['quantity']:
                        stock_warnings.append(
                            f'Quantity for "{product.title}" was reduced from {item["quantity"]} to {qty} '
                            'due to limited stock.'
                        )
                    line_specs.append((product, qty, product.price))
                    actual_subtotal += product.price * qty

                if not line_specs:
                    messages.error(request, 'Sorry, the items in your cart are currently out of stock.')
                    return redirect('cart:detail')

                actual_shipping = calculate_shipping(actual_subtotal)
                order = form.save(commit=False)
                if request.user.is_authenticated:
                    order.user = request.user
                order.status = 'pending'
                order.payment_status = 'unpaid'
                order.shipping_cost = actual_shipping
                order.total_amount = actual_subtotal + actual_shipping
                order.stock_adjusted = False
                order.save()

                for product, qty, price in line_specs:
                    OrderItem.objects.create(
                        order=order,
                        product=product,
                        price=price,
                        quantity=qty,
                    )

            for warning in stock_warnings:
                messages.warning(request, warning)

            try:
                session = create_checkout_session(request, order)
            except stripe.StripeError:
                order.delete()
                messages.error(
                    request,
                    'Unable to start Stripe Checkout right now. Please verify your Stripe keys and try again.',
                )
            else:
                request.session['last_order_id'] = order.id
                return redirect(session.url, permanent=False)
    else:
        form = CheckoutForm(initial=initial)

    return render(request, 'cart/checkout.html', {
        'form': form,
        'cart_items': items,
        'subtotal': subtotal,
        'shipping': shipping,
        'total': total,
        'stripe_ready': stripe_ready,
    })


@require_POST
def retry_payment(request, order_id):
    order = get_object_or_404(Order.objects.prefetch_related('items__product'), id=order_id)
    if not _can_view_order(request, order):
        messages.error(request, 'You do not have permission to pay for that order.')
        return redirect('store:home')
    if order.is_paid:
        messages.info(request, f'Order #{order.id} is already paid.')
        return redirect('cart:order_success', order_id=order.id)
    if not is_stripe_configured():
        messages.error(
            request,
            'Stripe is not configured yet. Set STRIPE_SECRET_KEY in your environment to accept payments.',
        )
        return redirect('cart:payment_cancel')

    # Ensure items are still available before sending user back to Stripe
    for item in order.items.all():
        if item.product.stock < item.quantity:
            messages.error(
                request,
                f'"{item.product.title}" no longer has enough stock ({item.product.stock} left).',
            )
            return redirect('cart:detail')

    try:
        session = create_checkout_session(request, order)
    except stripe.StripeError:
        messages.error(request, 'Could not start a new payment session. Please try again.')
        return redirect(f"{reverse('cart:payment_cancel')}?order_id={order.id}")

    if order.payment_status == 'failed':
        order.payment_status = 'unpaid'
        order.save(update_fields=['payment_status', 'updated_at'])

    request.session['last_order_id'] = order.id
    return redirect(session.url, permanent=False)


def payment_success(request):
    session_id = request.GET.get('session_id', '').strip()
    if not session_id:
        messages.error(request, 'Missing payment session ID.')
        return redirect('store:home')
    if not is_stripe_configured():
        messages.error(request, 'Stripe is not configured on this server.')
        return redirect('store:home')

    try:
        session = stripe.checkout.Session.retrieve(session_id, api_key=settings.STRIPE_SECRET_KEY)
    except stripe.StripeError:
        messages.error(request, 'Could not verify your payment session with Stripe.')
        return redirect('cart:detail')

    metadata = session.get('metadata') or {}
    order_id = metadata.get('order_id') or session.get('client_reference_id')
    order = Order.objects.filter(pk=order_id).first() if order_id else None
    if order is None:
        order = Order.objects.filter(stripe_checkout_session_id=session_id).first()
    if order is None:
        messages.error(request, 'Order for this payment session could not be found.')
        return redirect('store:home')

    if order.stripe_checkout_session_id and order.stripe_checkout_session_id != session_id:
        messages.error(request, 'Payment session does not match this order.')
        return redirect('store:home')

    if session.get('payment_status') == 'paid':
        order = fulfill_paid_order(
            order.id,
            payment_intent_id=session.get('payment_intent') or '',
            checkout_session_id=session_id,
        )
        Cart(request).clear()
        request.session['last_order_id'] = order.id
        messages.success(request, f'Payment confirmed! Order #{order.id} is now processing.')
        return redirect('cart:order_success', order_id=order.id)

    request.session['last_order_id'] = order.id
    messages.info(request, f'Payment for Order #{order.id} is not completed yet.')
    return redirect(f"{reverse('cart:payment_cancel')}?order_id={order.id}")


def payment_cancel(request):
    order = None
    order_id = request.GET.get('order_id')
    if order_id:
        candidate = Order.objects.prefetch_related('items__product').filter(pk=order_id).first()
        if candidate and _can_view_order(request, candidate):
            order = candidate
    return render(request, 'cart/payment_cancel.html', {'order': order})


@csrf_exempt
@require_POST
def stripe_webhook(request):
    if not settings.STRIPE_WEBHOOK_SECRET:
        return HttpResponse('Webhook secret not configured', status=400)

    payload = request.body
    sig_header = request.META.get('HTTP_STRIPE_SIGNATURE', '')

    try:
        event = stripe.Webhook.construct_event(
            payload,
            sig_header,
            settings.STRIPE_WEBHOOK_SECRET,
        )
    except (ValueError, stripe.SignatureVerificationError):
        return HttpResponse('Invalid webhook signature', status=400)

    event_type = event.get('type')
    session_obj = (event.get('data') or {}).get('object') or {}
    metadata = session_obj.get('metadata') or {}
    order_id = metadata.get('order_id') or session_obj.get('client_reference_id')

    if order_id:
        if event_type == 'checkout.session.completed':
            if session_obj.get('payment_status') == 'paid':
                fulfill_paid_order(
                    order_id,
                    payment_intent_id=session_obj.get('payment_intent') or '',
                    checkout_session_id=session_obj.get('id') or '',
                )
        elif event_type == 'checkout.session.async_payment_succeeded':
            fulfill_paid_order(
                order_id,
                payment_intent_id=session_obj.get('payment_intent') or '',
                checkout_session_id=session_obj.get('id') or '',
            )
        elif event_type in ('checkout.session.async_payment_failed', 'checkout.session.expired'):
            mark_order_payment_failed(order_id)

    return HttpResponse(status=200)


def order_success(request, order_id):
    order = get_object_or_404(Order.objects.prefetch_related('items__product'), id=order_id)
    if not _can_view_order(request, order):
        messages.error(request, 'You do not have permission to view that order.')
        return redirect('store:home')
    return render(request, 'cart/order_success.html', {'order': order})
