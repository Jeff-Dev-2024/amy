from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

User = get_user_model()


class AccountsTest(TestCase):
    def test_register_and_view_profile(self):
        resp = self.client.post(
            reverse('accounts:register'),
            {
                'username': 'newshopper',
                'first_name': 'Sam',
                'last_name': 'Buyer',
                'email': 'sam@example.com',
                'password1': 'Str0ngPass!99',
                'password2': 'Str0ngPass!99',
            },
        )
        self.assertRedirects(resp, reverse('store:home'))
        self.assertTrue(User.objects.filter(username='newshopper').exists())

        profile_resp = self.client.get(reverse('accounts:profile'))
        self.assertEqual(profile_resp.status_code, 200)
        self.assertContains(profile_resp, 'Sam Buyer')

    def test_profile_requires_login(self):
        resp = self.client.get(reverse('accounts:profile'))
        self.assertEqual(resp.status_code, 302)
        self.assertIn(reverse('accounts:login'), resp.url)
