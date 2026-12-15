from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.http import Http404
from django.views.decorators.http import require_POST
from .models import Property, RentalRequest, add_months, can_manage, refresh_leases
from .forms import PropertyForm, RentalRequestForm


def permission_denied(request, exception=None):
    return render(request, '403.html', status=403)


def owns(user, prop):
    return user.is_staff or prop.owner_id == user.id


@login_required
def home(request):
    refresh_leases()
    context = {
        'total': Property.objects.count(),
        'available': Property.objects.filter(status='Available').count(),
        'rented': Property.objects.filter(status='Rented').count(),
    }
    return render(request, 'home.html', context)


@login_required
def property_list(request):
    refresh_leases()
    properties = Property.objects.select_related('owner')
    q = request.GET.get('q', '').strip()
    ptype = request.GET.get('property_type', '')
    status = request.GET.get('status', '')
    if q:
        properties = properties.filter(Q(title__icontains=q) | Q(city__icontains=q))
    if ptype:
        properties = properties.filter(property_type=ptype)
    if status:
        properties = properties.filter(status=status)
    return render(request, 'rentals/property_list.html', {
        'properties': properties, 'q': q, 'ptype': ptype, 'status': status,
        'types': Property.TYPES, 'statuses': Property.STATUSES,
    })


@login_required
def property_detail(request, pk):
    refresh_leases()
    prop = get_object_or_404(Property, pk=pk)
    return render(request, 'rentals/property_detail.html', {'property': prop, 'lease': prop.active_lease()})


@login_required
def property_create(request):
    if not can_manage(request.user):
        raise PermissionDenied
    form = PropertyForm(request.POST or None, user=request.user)
    if request.method == 'POST' and form.is_valid():
        prop = form.save(commit=False)
        if not request.user.is_staff:
            prop.owner = request.user
        prop.save()
        messages.success(request, 'Property created.')
        return redirect('property_detail', pk=prop.pk)
    return render(request, 'rentals/property_form.html', {'form': form, 'title': 'Add property'})


@login_required
def property_update(request, pk):
    prop = get_object_or_404(Property, pk=pk)
    if not owns(request.user, prop):
        raise PermissionDenied
    form = PropertyForm(request.POST or None, instance=prop, user=request.user)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Property updated.')
        return redirect('property_detail', pk=prop.pk)
    return render(request, 'rentals/property_form.html', {'form': form, 'title': 'Edit property'})


@login_required
def property_delete(request, pk):
    refresh_leases()
    prop = get_object_or_404(Property, pk=pk)
    if not owns(request.user, prop):
        raise PermissionDenied
    lease = prop.active_lease()
    if request.method == 'POST':
        if lease and not request.user.is_staff:
            messages.error(request, 'This property has an active lease and cannot be deleted.')
            return redirect('property_detail', pk=prop.pk)
        prop.delete()
        messages.success(request, 'Property deleted.')
        return redirect('property_list')
    return render(request, 'rentals/property_confirm_delete.html', {'property': prop, 'lease': lease})


@login_required
def request_create(request, pk):
    refresh_leases()
    prop = get_object_or_404(Property, pk=pk)
    if prop.status != 'Available':
        messages.error(request, 'This property is not available.')
        return redirect('property_detail', pk=prop.pk)
    form = RentalRequestForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        rental = form.save(commit=False)
        rental.property = prop
        rental.tenant = request.user
        rental.save()
        messages.success(request, 'Request submitted.')
        return redirect('my_requests')
    return render(request, 'rentals/request_form.html', {'form': form, 'property': prop, 'title': 'Request to rent'})


@login_required
def my_requests(request):
    refresh_leases()
    requests_qs = RentalRequest.objects.filter(tenant=request.user).select_related('property')
    return render(request, 'rentals/my_requests.html', {'requests': requests_qs})


@login_required
def request_update(request, pk):
    rental = get_object_or_404(RentalRequest, pk=pk)
    if rental.tenant != request.user:
        raise PermissionDenied
    if rental.status != 'Pending':
        messages.error(request, 'Only pending requests can be edited.')
        return redirect('my_requests')
    form = RentalRequestForm(request.POST or None, instance=rental)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Request updated.')
        return redirect('my_requests')
    return render(request, 'rentals/request_form.html', {'form': form, 'property': rental.property, 'title': 'Edit request'})


@login_required
@require_POST
def request_delete(request, pk):
    rental = get_object_or_404(RentalRequest, pk=pk)
    if not request.user.is_staff:
        if rental.tenant != request.user:
            raise PermissionDenied
        if rental.status != 'Pending':
            messages.error(request, 'Only pending requests can be deleted.')
            return redirect('my_requests')
    rental.delete()
    messages.success(request, 'Request deleted.')
    return redirect('manage_requests' if request.user.is_staff else 'my_requests')


@login_required
def manage_requests(request):
    if not can_manage(request.user):
        raise PermissionDenied
    refresh_leases()
    requests_qs = RentalRequest.objects.select_related('property', 'tenant')
    if not request.user.is_staff:
        requests_qs = requests_qs.filter(property__owner=request.user)
    return render(request, 'rentals/manage_requests.html', {'requests': requests_qs})


@login_required
@require_POST
def request_decide(request, pk, action):
    refresh_leases()
    rental = get_object_or_404(RentalRequest, pk=pk)
    if not owns(request.user, rental.property):
        raise PermissionDenied
    if action not in ('approve', 'reject'):
        raise Http404
    if rental.status != 'Pending':
        messages.error(request, 'This request was already decided.')
    elif action == 'approve':
        if rental.property.status != 'Available':
            messages.error(request, 'Property is already rented.')
        else:
            rental.status = 'Approved'
            rental.end_date = add_months(rental.start_date, rental.tenure_months)
            rental.save()
            rental.property.status = 'Rented'
            rental.property.save()
            messages.success(request, 'Request approved.')
    else:
        rental.status = 'Rejected'
        rental.save()
        messages.success(request, 'Request rejected.')
    return redirect('manage_requests')
