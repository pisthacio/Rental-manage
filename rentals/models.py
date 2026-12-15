import calendar
from datetime import date, timedelta
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
from django.db.models import Q

_property = property


def add_months(d, months):
    m = d.month - 1 + months
    year, month = d.year + m // 12, m % 12 + 1
    return date(year, month, min(d.day, calendar.monthrange(year, month)[1]))


def is_owner(user):
    return user.is_authenticated and user.groups.filter(name='Owner').exists()


def can_manage(user):
    return user.is_staff or is_owner(user)


class Property(models.Model):
    TYPES = [('Flat', 'Flat'), ('House', 'House'), ('Shop', 'Shop')]
    STATUSES = [('Available', 'Available'), ('Rented', 'Rented')]
    owner = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name='properties')
    title = models.CharField(max_length=120)
    address = models.CharField(max_length=200)
    city = models.CharField(max_length=80)
    property_type = models.CharField(max_length=10, choices=TYPES)
    bedrooms = models.IntegerField(default=0)
    rent = models.DecimalField(max_digits=10, decimal_places=2)
    deposit = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    status = models.CharField(max_length=10, choices=STATUSES, default='Available')
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created', '-id']
        verbose_name_plural = 'properties'

    def __str__(self):
        return f'{self.title} ({self.city})'

    def active_lease(self):
        return self.requests.filter(status='Approved', end_date__gte=date.today()).first()


class RentalRequest(models.Model):
    STATUSES = [('Pending', 'Pending'), ('Approved', 'Approved'), ('Rejected', 'Rejected'), ('Expired', 'Expired')]
    property = models.ForeignKey(Property, on_delete=models.CASCADE, related_name='requests')
    tenant = models.ForeignKey(User, on_delete=models.CASCADE)
    start_date = models.DateField()
    tenure_months = models.PositiveSmallIntegerField(default=6, validators=[MinValueValidator(1), MaxValueValidator(60)])
    message = models.TextField(blank=True)
    status = models.CharField(max_length=10, choices=STATUSES, default='Pending')
    end_date = models.DateField(null=True, blank=True)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created', '-id']

    def __str__(self):
        return f'{self.tenant.username} -> {self.property.title} ({self.status})'

    @_property
    def total_outgoing(self):
        return self.property.rent * self.tenure_months + self.property.deposit

    @_property
    def net_cost_after_refund(self):
        return self.total_outgoing - self.property.deposit


def refresh_leases(today=None):
    today = today or date.today()
    expired = RentalRequest.objects.filter(status='Approved', end_date__lt=today)
    prop_ids = set(expired.values_list('property_id', flat=True))
    expired.update(status='Expired')
    for prop in Property.objects.filter(pk__in=prop_ids, status='Rented'):
        if not prop.requests.filter(status='Approved', end_date__gte=today).exists():
            prop.status = 'Available'
            prop.save()


def expiring_soon_for(user, days=30, today=None):
    today = today or date.today()
    qs = RentalRequest.objects.filter(
        status='Approved', end_date__gte=today, end_date__lte=today + timedelta(days=days)
    ).select_related('property', 'tenant')
    if not user.is_staff:
        qs = qs.filter(Q(tenant=user) | Q(property__owner=user))
    return qs.order_by('end_date')
