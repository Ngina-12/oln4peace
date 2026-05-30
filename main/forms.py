# main/forms.py
from django import forms
from .models import EmailSignup

class EmailSignupForm(forms.ModelForm):
    # Honeypot field to catch spam bots
    website = forms.CharField(
        required=False,
        widget=forms.HiddenInput(),
        label=""
    )

    class Meta:
        model = EmailSignup
        fields = ['email']
        widgets = {
            'email': forms.EmailInput(attrs={
                'placeholder': 'Enter your email address',
                'class': 'form-control',
                'autocomplete': 'email'
            })
        }

    def clean_website(self):
        """If the honeypot field is filled, it's likely a bot"""
        website = self.cleaned_data.get('website')
        if website:
            raise forms.ValidationError("Invalid submission")
        return website

    def clean_email(self):
        """Extra email validation"""
        email = self.cleaned_data.get('email')
        if email and len(email) > 254:
            raise forms.ValidationError("Email is too long.")
        return email