from decimal import Decimal

from django.contrib import messages
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from store.models import Product

from .cart import Cart
from .forms import CheckoutForm
from .models import Order, OrderItem


def cart_detail(request):
    cart = Cart(request)
    items = list(cart)
    subtotal = sum((item['total_price'] for item in items), Decimal('0.00'))
    shipping = Decimal('0.00') if (not items or subtotal >= Decimal('50.00')) else Decimal('5.99')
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
    shipping = Decimal('0.00') if subtotal >= Decimal('50.00') else Decimal('5.99')
    total = subtotal + shipping

    initial = {}
    if request.user.is_authenticated:
        initial = {
            'full_name': request.user.get_full_name() or request.user.username,
            'email': request.user.email,
        }

    if request.method == 'POST':
        form = CheckoutForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                order = form.save(commit=False)
                if request.user.is_authenticated:
                    order.user = request.user
                order.total_amount = Decimal('0.00')
                order.save()

                actual_subtotal = Decimal('0.00')
                created_any = False
                for item in items:
                    product = Product.objects.select_for_update().get(pk=item['product'].pk)
                    qty = min(item['quantity'], product.stock) if product.stock > 0 else 0
                    if qty <= 0:
                        continue
                    OrderItem.objects.create(
                        order=order,
                        product=product,
                        price=product.price,
                        quantity=qty,
                    )
                    actual_subtotal += product.price * qty
                    product.stock -= qty
                    product.save(update_fields=['stock'])
                    created_any = True

                if not created_any:
                    order.delete()
                    messages.error(request, 'Sorry, the items in your cart are currently out of stock.')
                    return redirect('cart:detail')

                actual_shipping = Decimal('0.00') if actual_subtotal >= Decimal('50.00') else Decimal('5.99')
                order.total_amount = actual_subtotal + actual_shipping
                order.save(update_fields=['total_amount'])

            cart.clear()
            request.session['last_order_id'] = order.id
            messages.success(request, f'Order #{order.id} placed successfully! (Demo checkout)')
            return redirect('cart:order_success', order_id=order.id)
    else:
        form = CheckoutForm(initial=initial)

    return render(request, 'cart/checkout.html', {
        'form': form,
        'cart_items': items,
        'subtotal': subtotal,
        'shipping': shipping,
        'total': total,
    })


def order_success(request, order_id):
    order = get_object_or_404(Order.objects.prefetch_related('items__product'), id=order_id)
    is_owner = request.user.is_authenticated and order.user_id == request.user.id
    is_recent_session_order = request.session.get('last_order_id') == order.id
    if not (is_owner or is_recent_session_order or (request.user.is_authenticated and request.user.is_staff)):
        messages.error(request, 'You do not have permission to view that order.')
        return redirect('store:home')
    return render(request, 'cart/order_success.html', {'order': order})
