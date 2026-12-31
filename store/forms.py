from django import forms

from .models import Review


class ReviewForm(forms.ModelForm):
    rating = forms.ChoiceField(
        choices=[(i, f'{i} star' + ('s' if i != 1 else '')) for i in range(5, 0, -1)],
        widget=forms.Select(attrs={'class': 'form-input'}),
    )

    class Meta:
        model = Review
        fields = ['rating', 'title', 'body']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'Summarize your review'}),
            'body': forms.Textarea(attrs={
                'class': 'form-input',
                'rows': 4,
                'placeholder': 'What did you like or dislike?',
            }),
        }

    def clean_rating(self):
        return int(self.cleaned_data['rating'])
