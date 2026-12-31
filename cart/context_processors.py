from store.models import Category

from .cart import Cart


def cart_and_categories(request):
    return {
        'cart': Cart(request),
        'nav_categories': Category.objects.all(),
    }
