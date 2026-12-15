from datetime import date
from django import forms
from django.contrib.auth.models import User
from .models import Property, RentalRequest


class PropertyForm(forms.ModelForm):
    class Meta:
        model = Property
        fields = ['title', 'address', 'city', 'property_type', 'bedrooms', 'rent', 'deposit', 'status', 'owner']
        labels = {
            'title': 'Title', 'address': 'Address', 'city': 'City',
            'property_type': 'Property type', 'bedrooms': 'Bedrooms',
            'rent': 'Monthly rent (₹)', 'deposit': 'Security deposit (₹, refundable)',
            'status': 'Status', 'owner': 'Owner',
        }
        error_messages = {
            'title': {'required': 'Please enter a title.'},
            'address': {'required': 'Please enter an address.'},
            'city': {'required': 'Please enter a city.'},
            'property_type': {'required': 'Please choose a property type.'},
            'bedrooms': {'required': 'Please enter the number of bedrooms.', 'invalid': 'Enter a whole number.'},
            'rent': {'required': 'Please enter the rent.', 'invalid': 'Enter a valid amount.'},
            'deposit': {'required': 'Please enter the deposit (0 if none).', 'invalid': 'Enter a valid amount.'},
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        if user is not None and user.is_staff:
            self.fields['owner'].queryset = User.objects.filter(groups__name='Owner')
            self.fields['owner'].required = False
            self.fields['owner'].empty_label = '— No owner —'
        else:
            del self.fields['owner']

    def clean_rent(self):
        rent = self.cleaned_data['rent']
        if rent <= 0:
            raise forms.ValidationError('Rent must be greater than 0.')
        return rent

    def clean_bedrooms(self):
        bedrooms = self.cleaned_data['bedrooms']
        if bedrooms < 0:
            raise forms.ValidationError('Bedrooms cannot be negative.')
        return bedrooms

    def clean_deposit(self):
        deposit = self.cleaned_data['deposit']
        if deposit < 0:
            raise forms.ValidationError('Deposit cannot be negative.')
        return deposit


class RentalRequestForm(forms.ModelForm):
    class Meta:
        model = RentalRequest
        exclude = ['property', 'tenant', 'status', 'end_date', 'created']
        labels = {'start_date': 'Desired start date', 'tenure_months': 'Tenure (months)', 'message': 'Message to the owner'}
        error_messages = {
            'start_date': {'required': 'Please choose a start date.', 'invalid': 'Enter a valid date (YYYY-MM-DD).'},
            'tenure_months': {'required': 'Please enter the tenure in months.', 'invalid': 'Enter a whole number of months.'},
        }
        widgets = {
            'start_date': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'tenure_months': forms.NumberInput(attrs={'min': 1, 'max': 60}),
            'message': forms.Textarea(attrs={'rows': 3}),
        }

    def clean_start_date(self):
        start = self.cleaned_data['start_date']
        if start < date.today():
            raise forms.ValidationError('Start date cannot be in the past.')
        return start

    def clean_tenure_months(self):
        months = self.cleaned_data['tenure_months']
        if months < 1 or months > 60:
            raise forms.ValidationError('Tenure must be between 1 and 60 months.')
        return months
