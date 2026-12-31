from django import forms

from .models import Order


class CheckoutForm(forms.ModelForm):
    class Meta:
        model = Order
        fields = ['full_name', 'email', 'address', 'city', 'state', 'postal_code']
        widgets = {
            'full_name': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'Jane Doe'}),
            'email': forms.EmailInput(attrs={'class': 'form-input', 'placeholder': 'jane@example.com'}),
            'address': forms.TextInput(attrs={'class': 'form-input', 'placeholder': '123 Market St, Apt 4B'}),
            'city': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'Seattle'}),
            'state': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'WA'}),
            'postal_code': forms.TextInput(attrs={'class': 'form-input', 'placeholder': '98101'}),
        }
