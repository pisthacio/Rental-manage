from datetime import date, timedelta
from django.contrib.auth.models import User, Group
from django.core.management.base import BaseCommand
from rentals.models import Property, RentalRequest, add_months

PROPERTIES = [
    ('owner1', 'Sunny Downtown Flat', '12 Marine Drive', 'Mumbai', 'Flat', 2, '25000', '50000'),
    ('owner1', 'Family Garden House', '48 Oak Avenue', 'Pune', 'House', 4, '45000', '90000'),
    ('owner1', 'Corner Retail Shop', '5 Market Square', 'Delhi', 'Shop', 0, '60000', '120000'),
    ('owner2', 'Cozy Studio Flat', '77 Pine Road', 'Bengaluru', 'Flat', 1, '12000', '24000'),
    ('owner2', 'Lakeside Cottage', '3 Lake Drive', 'Hyderabad', 'House', 3, '38000', '76000'),
    ('owner2', 'Highstreet Boutique Shop', '210 High Street', 'Chennai', 'Shop', 0, '80000', '160000'),
    ('owner2', 'Hillview Apartment', '9 Hill Road', 'Bengaluru', 'Flat', 3, '30000', '60000'),
]


def make_user(username, password, **extra):
    user, created = User.objects.get_or_create(username=username, defaults=extra)
    if created:
        user.set_password(password)
        user.save()
    return user


class Command(BaseCommand):
    help = 'Seed demo users, properties and requests'

    def handle(self, *args, **options):
        group, _ = Group.objects.get_or_create(name='Owner')
        make_user('admin', 'admin12345', is_staff=True, is_superuser=True, email='admin@example.com')
        owners = {}
        for name in ('owner1', 'owner2'):
            owners[name] = make_user(name, 'owner12345')
            owners[name].groups.add(group)
        tenant1 = make_user('tenant1', 'tenant12345')
        tenant2 = make_user('tenant2', 'tenant12345')
        if not Property.objects.exists():
            props = [Property.objects.create(owner=owners[o], title=t, address=a, city=c, property_type=ty,
                                             bedrooms=b, rent=r, deposit=d)
                     for o, t, a, c, ty, b, r, d in PROPERTIES]
            today = date.today()
            start = add_months(today + timedelta(days=15), -6)
            RentalRequest.objects.create(property=props[0], tenant=tenant1, start_date=start, tenure_months=6,
                                         end_date=add_months(start, 6), status='Approved', message='Seed lease')
            props[0].status = 'Rented'
            props[0].save()
            RentalRequest.objects.create(property=props[3], tenant=tenant2, tenure_months=12,
                                         start_date=today + timedelta(days=10), message='Interested in a long stay')
        self.stdout.write(self.style.SUCCESS('Seed data ready.'))
