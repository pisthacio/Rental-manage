from datetime import date, timedelta
from django.contrib.auth.models import User, Group
from django.test import TestCase
from django.urls import reverse
from .models import Property, RentalRequest, refresh_leases, add_months

PW = 'pw12345!x'


class BaseCase(TestCase):
    def setUp(self):
        group = Group.objects.get_or_create(name='Owner')[0]
        self.admin = User.objects.create_user('boss', password=PW, is_staff=True)
        self.owner1 = User.objects.create_user('owner1', password=PW)
        self.owner2 = User.objects.create_user('owner2', password=PW)
        self.owner1.groups.add(group)
        self.owner2.groups.add(group)
        self.tenant = User.objects.create_user('tenant', password=PW)
        self.other = User.objects.create_user('other', password=PW)
        self.p1 = self.prop(self.owner1, 'Sunny Flat', 'Paris', 'Flat')
        self.p2 = self.prop(self.owner2, 'Big Shop', 'Rome', 'Shop', status='Rented')
        self.future = date.today() + timedelta(days=10)
        self.r1 = self.req(self.p1)

    def prop(self, owner, title, city, ptype, **kw):
        data = dict(owner=owner, title=title, address='1 St', city=city, property_type=ptype,
                    bedrooms=2, rent=1000, deposit=2000)
        data.update(kw)
        return Property.objects.create(**data)

    def req(self, prop, tenant=None, **kw):
        data = dict(property=prop, tenant=tenant or self.tenant, start_date=self.future, tenure_months=6)
        data.update(kw)
        return RentalRequest.objects.create(**data)

    def login(self, user):
        self.client.login(username=user.username, password=PW)

    def decide(self, req, action):
        return self.client.post(reverse('request_decide', args=[req.pk, action]))


class AccessTests(BaseCase):
    def test_1_logged_out_redirected(self):
        urls = [reverse('home'), reverse('property_list'), reverse('property_detail', args=[self.p1.pk]),
                reverse('property_create'), reverse('property_update', args=[self.p1.pk]),
                reverse('property_delete', args=[self.p1.pk]), reverse('request_create', args=[self.p1.pk]),
                reverse('my_requests'), reverse('request_update', args=[self.r1.pk]), reverse('manage_requests'),
                reverse('request_delete', args=[self.r1.pk]), reverse('request_decide', args=[self.r1.pk, 'approve'])]
        for url in urls:
            for method in (self.client.get, self.client.post):
                r = method(url)
                self.assertEqual(r.status_code, 302, url)
                self.assertTrue(r.url.startswith(reverse('login')), url)
        self.r1.refresh_from_db()
        self.assertEqual(self.r1.status, 'Pending')
        self.assertTrue(Property.objects.filter(pk=self.p1.pk).exists())

    def test_2_tenant_gets_403(self):
        self.login(self.tenant)
        for url in [reverse('property_create'), reverse('property_update', args=[self.p1.pk]),
                    reverse('property_delete', args=[self.p1.pk]), reverse('manage_requests')]:
            r = self.client.get(url)
            self.assertEqual(r.status_code, 403, url)
            self.assertContains(r, 'Access denied', status_code=403)
        self.assertEqual(self.client.post(reverse('property_delete', args=[self.p1.pk])).status_code, 403)
        self.assertEqual(self.decide(self.r1, 'approve').status_code, 403)
        self.assertTrue(Property.objects.filter(pk=self.p1.pk).exists())

    def test_3_owner_only_own_properties(self):
        self.login(self.owner1)
        data = {'title': 'Edited', 'address': '1 St', 'city': 'Paris', 'property_type': 'Flat',
                'bedrooms': 2, 'rent': '1000', 'deposit': '2000', 'status': 'Available'}
        self.assertEqual(self.client.get(reverse('property_update', args=[self.p1.pk])).status_code, 200)
        self.client.post(reverse('property_update', args=[self.p1.pk]), data)
        self.p1.refresh_from_db()
        self.assertEqual(self.p1.title, 'Edited')
        self.assertEqual(self.p1.owner, self.owner1)
        self.assertEqual(self.client.get(reverse('property_update', args=[self.p2.pk])).status_code, 403)
        self.assertEqual(self.client.post(reverse('property_update', args=[self.p2.pk]), data).status_code, 403)
        self.assertEqual(self.client.get(reverse('property_delete', args=[self.p2.pk])).status_code, 403)
        self.assertEqual(self.client.post(reverse('property_delete', args=[self.p2.pk])).status_code, 403)
        self.p2.refresh_from_db()
        self.assertNotEqual(self.p2.title, 'Edited')
        self.client.post(reverse('property_delete', args=[self.p1.pk]))
        self.assertFalse(Property.objects.filter(pk=self.p1.pk).exists())

    def test_3b_owner_create_sets_owner(self):
        self.login(self.owner2)
        data = {'title': 'Mine', 'address': '9 St', 'city': 'Oslo', 'property_type': 'House',
                'bedrooms': 3, 'rent': '1500', 'deposit': '0', 'status': 'Available', 'owner': self.owner1.pk}
        self.client.post(reverse('property_create'), data)
        self.assertEqual(Property.objects.get(title='Mine').owner, self.owner2)

    def test_4_owner_decides_only_own_requests(self):
        r_own2 = self.req(self.p1, tenant=self.other)
        foreign_prop = self.prop(self.owner2, 'Foreign', 'Rome', 'Flat')
        r_foreign = self.req(foreign_prop)
        self.login(self.owner1)
        page = self.client.get(reverse('manage_requests'))
        self.assertEqual(page.status_code, 200)
        self.assertEqual({r.pk for r in page.context['requests']}, {self.r1.pk, r_own2.pk})
        self.assertEqual(self.decide(self.r1, 'approve').status_code, 302)
        self.r1.refresh_from_db()
        self.assertEqual(self.r1.status, 'Approved')
        self.decide(r_own2, 'reject')
        r_own2.refresh_from_db()
        self.assertEqual(r_own2.status, 'Rejected')
        for action in ('approve', 'reject'):
            self.assertEqual(self.decide(r_foreign, action).status_code, 403)
        r_foreign.refresh_from_db()
        self.assertEqual(r_foreign.status, 'Pending')
        foreign_prop.refresh_from_db()
        self.assertEqual(foreign_prop.status, 'Available')

    def test_5_admin_can_do_everything(self):
        self.login(self.admin)
        data = {'title': 'Admin Home', 'address': '1 St', 'city': 'Oslo', 'property_type': 'House',
                'bedrooms': 3, 'rent': '1500', 'deposit': '500', 'status': 'Available', 'owner': self.owner2.pk}
        self.client.post(reverse('property_create'), data)
        prop = Property.objects.get(title='Admin Home')
        self.assertEqual(prop.owner, self.owner2)
        data['title'] = 'Admin Edited'
        self.client.post(reverse('property_update', args=[prop.pk]), data)
        prop.refresh_from_db()
        self.assertEqual(prop.title, 'Admin Edited')
        self.client.post(reverse('property_update', args=[self.p1.pk]), dict(data, title='Other Edit'))
        self.p1.refresh_from_db()
        self.assertEqual(self.p1.title, 'Other Edit')
        self.assertEqual(self.client.get(reverse('manage_requests')).status_code, 200)
        self.assertEqual(len(self.client.get(reverse('manage_requests')).context['requests']), 1)
        self.decide(self.r1, 'approve')
        self.r1.refresh_from_db()
        self.assertEqual(self.r1.status, 'Approved')
        self.client.post(reverse('property_delete', args=[prop.pk]))
        self.assertFalse(Property.objects.filter(pk=prop.pk).exists())
        r2 = self.req(self.p2)
        self.client.post(reverse('request_delete', args=[r2.pk]))
        self.assertFalse(RentalRequest.objects.filter(pk=r2.pk).exists())


class LeaseTests(BaseCase):
    def approved_lease(self, prop, end):
        start = add_months(end, -6)
        prop.status = 'Rented'
        prop.save()
        return self.req(prop, start_date=start, end_date=end, status='Approved')

    def test_6_active_lease_blocks_owner_delete_not_admin(self):
        self.approved_lease(self.p1, date.today() + timedelta(days=60))
        self.login(self.owner1)
        r = self.client.post(reverse('property_delete', args=[self.p1.pk]))
        self.assertEqual(r.status_code, 302)
        self.assertTrue(Property.objects.filter(pk=self.p1.pk).exists())
        self.client.logout()
        self.login(self.admin)
        self.client.post(reverse('property_delete', args=[self.p1.pk]))
        self.assertFalse(Property.objects.filter(pk=self.p1.pk).exists())

    def test_7_approve_sets_end_date_and_rented(self):
        a = self.prop(self.owner1, 'A', 'X', 'Flat')
        b = self.prop(self.owner1, 'B', 'X', 'Flat')
        ra = self.req(a, start_date=date(2040, 1, 31), tenure_months=1)
        rb = self.req(b, start_date=date(2040, 3, 15), tenure_months=6)
        self.login(self.owner1)
        self.decide(ra, 'approve')
        self.decide(rb, 'approve')
        for obj in (a, b, ra, rb):
            obj.refresh_from_db()
        self.assertEqual(ra.end_date, date(2040, 2, 29))
        self.assertEqual(rb.end_date, date(2040, 9, 15))
        self.assertEqual((ra.status, a.status), ('Approved', 'Rented'))
        self.assertEqual((rb.status, b.status), ('Approved', 'Rented'))

    def test_8_refresh_leases(self):
        expired = self.approved_lease(self.p1, date.today() - timedelta(days=1))
        active = self.approved_lease(self.p2, date.today() + timedelta(days=30))
        refresh_leases()
        for obj in (expired, active, self.p1, self.p2):
            obj.refresh_from_db()
        self.assertEqual(expired.status, 'Expired')
        self.assertEqual(self.p1.status, 'Available')
        self.assertEqual(active.status, 'Approved')
        self.assertEqual(self.p2.status, 'Rented')

    def test_8b_views_refresh_leases(self):
        expired = self.approved_lease(self.p1, date.today() - timedelta(days=2))
        self.login(self.tenant)
        self.client.get(reverse('property_list'))
        expired.refresh_from_db()
        self.p1.refresh_from_db()
        self.assertEqual(expired.status, 'Expired')
        self.assertEqual(self.p1.status, 'Available')

    def test_9_expiring_soon_alert(self):
        self.approved_lease(self.p1, date.today() + timedelta(days=10))
        for user in (self.owner1, self.tenant, self.admin):
            self.client.logout()
            self.login(user)
            r = self.client.get(reverse('home'))
            self.assertEqual(len(r.context['expiring_leases']), 1, user.username)
            self.assertContains(r, 'Lease expiring soon')
        for user in (self.other, self.owner2):
            self.client.logout()
            self.login(user)
            r = self.client.get(reverse('home'))
            self.assertEqual(len(r.context['expiring_leases']), 0, user.username)
            self.assertNotContains(r, 'Lease expiring soon')

    def test_9b_far_lease_no_alert(self):
        self.approved_lease(self.p1, date.today() + timedelta(days=90))
        self.login(self.tenant)
        self.assertNotContains(self.client.get(reverse('home')), 'Lease expiring soon')

    def test_10_cost_properties(self):
        prop = self.prop(self.owner1, 'Cost', 'X', 'Flat', rent=1000, deposit=2000)
        r = self.req(prop, tenure_months=6)
        self.assertEqual(r.total_outgoing, 8000)
        self.assertEqual(r.net_cost_after_refund, 6000)
        self.login(self.tenant)
        page = self.client.get(reverse('my_requests'))
        self.assertContains(page, '₹8000')
        self.assertContains(page, '₹6000')


class ListTests(BaseCase):
    def test_11_search_and_filters(self):
        self.login(self.tenant)
        url = reverse('property_list')
        titles = lambda qs: {p.title for p in self.client.get(url, qs).context['properties']}
        self.assertEqual(titles({}), {'Sunny Flat', 'Big Shop'})
        self.assertEqual(titles({'q': 'sunny'}), {'Sunny Flat'})
        self.assertEqual(titles({'q': 'ROME'}), {'Big Shop'})
        self.assertEqual(titles({'q': 'zzz'}), set())
        self.assertEqual(titles({'property_type': 'Shop'}), {'Big Shop'})
        self.assertEqual(titles({'property_type': 'Flat'}), {'Sunny Flat'})
        self.assertEqual(titles({'status': 'Available'}), {'Sunny Flat'})
        self.assertEqual(titles({'status': 'Rented'}), {'Big Shop'})
        self.assertEqual(titles({'q': 'rome', 'status': 'Available'}), set())
        self.assertEqual(titles({'q': 'rome', 'property_type': 'Shop', 'status': 'Rented'}), {'Big Shop'})


class FormTests(BaseCase):
    def test_validation(self):
        self.login(self.owner1)
        bad = {'title': 'X', 'address': 'Y', 'city': 'Z', 'property_type': 'Flat',
               'bedrooms': -1, 'rent': '0', 'deposit': '-5', 'status': 'Available'}
        r = self.client.post(reverse('property_create'), bad)
        self.assertContains(r, 'Rent must be greater than 0.')
        self.assertContains(r, 'Bedrooms cannot be negative.')
        self.assertContains(r, 'Deposit cannot be negative.')
        self.client.logout()
        self.login(self.tenant)
        past = (date.today() - timedelta(days=1)).isoformat()
        r = self.client.post(reverse('request_create', args=[self.p1.pk]), {'start_date': past, 'tenure_months': 6})
        self.assertContains(r, 'Start date cannot be in the past.')
        r = self.client.post(reverse('request_create', args=[self.p1.pk]), {'start_date': self.future.isoformat(), 'tenure_months': 0})
        self.assertContains(r, 'Tenure must be between 1 and 60 months.')
        self.client.post(reverse('request_create', args=[self.p1.pk]),
                         {'start_date': self.future.isoformat(), 'tenure_months': 3, 'status': 'Approved', 'tenant': self.other.pk})
        new = RentalRequest.objects.get(tenure_months=3)
        self.assertEqual((new.tenant, new.status, new.end_date), (self.tenant, 'Pending', None))
        r = self.client.post(reverse('request_create', args=[self.p2.pk]), {'start_date': self.future.isoformat(), 'tenure_months': 3})
        self.assertRedirects(r, reverse('property_detail', args=[self.p2.pk]))


class AccountTests(TestCase):
    def test_signup_is_plain_user_and_nav_by_role(self):
        r = self.client.post(reverse('signup'), {'username': 'newbie', 'password1': 'Str0ng-pass-99', 'password2': 'Str0ng-pass-99'})
        self.assertRedirects(r, reverse('home'))
        user = User.objects.get(username='newbie')
        self.assertFalse(user.is_staff)
        self.assertFalse(user.groups.exists())
        self.assertNotContains(self.client.get(reverse('property_list')), 'Add Property')
        self.client.post(reverse('logout'))
        self.assertEqual(self.client.get(reverse('home')).status_code, 302)
