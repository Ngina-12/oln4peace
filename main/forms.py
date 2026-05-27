# main/forms.py
from django import forms
from .models import EmailSignup  # ← Change this if your model name is different

class EmailSignupForm(forms.ModelForm):
    # Honeypot field to catch spam bots (hidden from real users)
    website = forms.CharField(
        required=False,
        widget=forms.HiddenInput(),
        label=""  # Don't show any label
    )

    class Meta:
        model = EmailSignup
        fields = ['email']
        widgets = {
            'email': forms.EmailInput(attrs={
                'placeholder': 'Enter your email address',
                'class': 'form-control'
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
        if email:
            # Optional: You can add more custom validation here
            if len(email) > 254:
                raise forms.ValidationError("Email is too long.")
        return email