from django.contrib import admin

from .models import Order, OrderItem


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    raw_id_fields = ('product',)
    extra = 0


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'full_name',
        'email',
        'status',
        'payment_status',
        'total_amount',
        'paid_at',
        'created_at',
    )
    list_filter = ('status', 'payment_status', 'created_at')
    list_editable = ('status',)
    search_fields = ('full_name', 'email', 'address', 'city', 'stripe_checkout_session_id', 'stripe_payment_intent_id')
    readonly_fields = ('stripe_checkout_session_id', 'stripe_payment_intent_id', 'paid_at', 'stock_adjusted')
    inlines = [OrderItemInline]
