from django.contrib import messages
from django.db.models import Avg, Q
from django.shortcuts import get_object_or_404, redirect, render

from .forms import ReviewForm
from .models import Category, Product, Review


def home(request):
    categories = Category.objects.all()
    featured_products = Product.objects.filter(is_active=True, is_featured=True).select_related('category')[:8]
    deals = (
        Product.objects.filter(is_active=True, original_price__isnull=False)
        .select_related('category')[:4]
    )
    return render(request, 'store/home.html', {
        'categories': categories,
        'featured_products': featured_products,
        'deals': deals,
    })


def product_list(request, category_slug=None):
    products = Product.objects.filter(is_active=True).select_related('category')
    current_category = None
    query = request.GET.get('q', '').strip()
    sort = request.GET.get('sort', 'featured')
    category_param = request.GET.get('category', '').strip()

    effective_slug = category_slug or category_param
    if effective_slug:
        current_category = get_object_or_404(Category, slug=effective_slug)
        products = products.filter(category=current_category)

    if query:
        products = products.filter(
            Q(title__icontains=query) | Q(description__icontains=query) | Q(category__name__icontains=query)
        )

    if sort == 'price_asc':
        products = products.order_by('price')
    elif sort == 'price_desc':
        products = products.order_by('-price')
    elif sort == 'newest':
        products = products.order_by('-created_at')
    elif sort == 'rating':
        products = products.annotate(avg_rating=Avg('reviews__rating')).order_by('-avg_rating', '-is_featured')
    else:
        products = products.order_by('-is_featured', '-created_at')

    return render(request, 'store/product_list.html', {
        'products': products,
        'current_category': current_category,
        'query': query,
        'sort': sort,
    })


def product_detail(request, slug):
    product = get_object_or_404(
        Product.objects.select_related('category'),
        slug=slug,
        is_active=True,
    )
    reviews = product.reviews.select_related('user')
    related_products = (
        Product.objects.filter(category=product.category, is_active=True)
        .exclude(pk=product.pk)[:4]
    )
    existing_review = None
    if request.user.is_authenticated:
        existing_review = Review.objects.filter(product=product, user=request.user).first()

    if request.method == 'POST':
        if not request.user.is_authenticated:
            messages.info(request, 'Please sign in to post a review.')
            return redirect('accounts:login')
        review_form = ReviewForm(request.POST, instance=existing_review)
        if review_form.is_valid():
            review = review_form.save(commit=False)
            review.product = product
            review.user = request.user
            review.save()
            messages.success(
                request,
                'Your review was updated.' if existing_review else 'Thank you! Your review has been posted.',
            )
            return redirect(product.get_absolute_url())
    else:
        review_form = ReviewForm(instance=existing_review)

    return render(request, 'store/product_detail.html', {
        'product': product,
        'reviews': reviews,
        'related_products': related_products,
        'review_form': review_form,
        'existing_review': existing_review,
    })
