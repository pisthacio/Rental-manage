from django.contrib import admin
from .models import Property, RentalRequest


@admin.register(Property)
class PropertyAdmin(admin.ModelAdmin):
    list_display = ('title', 'city', 'owner', 'property_type', 'bedrooms', 'rent', 'deposit', 'status', 'created')
    search_fields = ('title', 'address', 'city', 'owner__username')
    list_filter = ('property_type', 'status')


@admin.register(RentalRequest)
class RentalRequestAdmin(admin.ModelAdmin):
    list_display = ('property', 'tenant', 'start_date', 'tenure_months', 'end_date', 'status', 'created')
    search_fields = ('property__title', 'tenant__username')
    list_filter = ('status',)
