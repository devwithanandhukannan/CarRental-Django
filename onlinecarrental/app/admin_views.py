import base64
import json
import string
import uuid
from django.shortcuts import render, redirect
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.models import User
from django.shortcuts import render, redirect
from django.contrib.auth.models import User
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.hashers import check_password, make_password
from functools import cache, wraps
from django.views.generic import TemplateView
from django.shortcuts import render, redirect, get_object_or_404
from django.http import HttpResponse, HttpResponseBadRequest, JsonResponse
from .models import Address, Assistance, CleaningService, Customer, HelpRequest, HelpRequestMessage, Order, Review, Vehicle
from .models import SparePart
from django.contrib import messages
from .models import Vehicle, Booking
from datetime import datetime
from django.utils import timezone
from django.db.models import Sum, Count
import random
from django.http import JsonResponse
from datetime import datetime, timedelta
from django.shortcuts import render
from django.shortcuts import render, get_object_or_404, redirect
from django.http import JsonResponse
from django.contrib import messages
from django.db import transaction
from decimal import Decimal
import json
from .models import SparePart, Customer, Address, Order
import requests
from django.shortcuts import redirect
from django.contrib import messages
import json
import requests
from django.http import JsonResponse
from django.shortcuts import render
from functools import wraps



def check_admin_log(request):
    return 'admin_id' in request.session

def admin_required(view_func):
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if check_admin_log(request):
            return view_func(request, *args, **kwargs)
        return redirect('admin:admin_login') 
    return wrapper

def admin_login(request):
    error_message = None
    if 'admin_id' in request.session:
        return redirect('admin:admin_dashboard')
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)
        if user and user.is_staff:
            request.session['admin_id'] = user.id
            return redirect('admin:admin_dashboard')
        else:
            error_message = "Invalid credentials or not an admin."
    return render(request, 'admin/admin_login.html', {'error_message': error_message})


@admin_required
def admin_dashboard(request):
    # Vehicle Statistics
    total_vehicles = Vehicle.objects.count()
    available_vehicles = Vehicle.objects.filter(availability='Available').count()
    booked_vehicles = Vehicle.objects.filter(availability='Booked').count()
    
    # Customer Statistics
    total_customers = Customer.objects.count()
    new_customers = Customer.objects.filter(user__date_joined__gte=timezone.now().date() - timedelta(days=30)).count()
    
    # Booking Statistics
    total_bookings = Booking.objects.count()
    active_bookings = Booking.objects.filter(booking_status='Confirmed', return_status='Pending').count()
    total_revenue = Booking.objects.filter(payment_status='Paid').aggregate(Sum('total_price'))['total_price__sum'] or 0
    
    # Order Statistics
    total_orders = Order.objects.count()
    pending_orders = Order.objects.filter(order_status='Pending').count()
    total_parts_revenue = Order.objects.filter(payment_status='Paid').aggregate(Sum('total_price'))['total_price__sum'] or 0
    
    # Chart Data
    booking_status_data = Booking.objects.values('booking_status').annotate(count=Count('id'))
    vehicle_type_data = Vehicle.objects.values('vehicle_type').annotate(count=Count('id'))
    
    context = {
        'total_vehicles': total_vehicles,
        'available_vehicles': available_vehicles,
        'booked_vehicles': booked_vehicles,
        'total_customers': total_customers,
        'new_customers': new_customers,
        'total_bookings': total_bookings,
        'active_bookings': active_bookings,
        'total_revenue': total_revenue,
        'total_orders': total_orders,
        'pending_orders': pending_orders,
        'total_parts_revenue': total_parts_revenue,
        'booking_status_data': list(booking_status_data),
        'vehicle_type_data': list(vehicle_type_data),
    }
    
    return render(request, 'admin/admin_dashboard.html', context)

@admin_required
def admin_logout(request):
    if 'admin_id' in request.session:
        del request.session['admin_id']
    return redirect('admin:admin_login')

from django.shortcuts import render, get_object_or_404
from django.http import JsonResponse
from .models import Booking, BookingImage
from django.views.decorators.http import require_POST

@require_POST
def verify_booking(request, booking_id):
    booking = get_object_or_404(Booking, id=booking_id)
    booking_images = booking.images.all()
    
    images_data = []
    for image in booking_images:
        images_data.append({
            'front_image': image.front_image.url,
            'back_image': image.back_image.url,
            'left_image': image.left_image.url,
            'right_image': image.right_image.url,
            'verification_status': image.verification_status,
            'front_result': image.front_result or 'N/A',
            'back_result': image.back_result or 'N/A',
            'left_result': image.left_result or 'N/A',
            'right_result': image.right_result or 'N/A',
            'condition_notes': image.condition_notes or 'No notes available'
        })
    
    response_data = {
        'booking_id': booking.id,
        'images': images_data if images_data else None,
        'has_images': bool(images_data)
    }
    print(response_data)
    
    return JsonResponse(response_data)

@admin_required
def add_vehicle(request):
    if request.method == "POST":
        required_fields = ['brand', 'model', 'number_plate', 'price_per_day', 'mileage', 'fuel_type', 'transmission_type', 'availability']
        
        missing_fields = [field for field in required_fields if not request.POST.get(field, '').strip()]
        if missing_fields:
            for field in missing_fields:
                messages.error(request, f"{field.replace('_', ' ').capitalize()} is required.")
            return redirect('user:vehicle_list')
        
        image = request.FILES.get('image')
        
        Vehicle.objects.create(
            brand=request.POST['brand'].strip(),
            model=request.POST['model'].strip(),
            number_plate=request.POST['number_plate'].strip(),
            price_per_day=request.POST['price_per_day'],
            mileage=request.POST['mileage'],
            fuel_type=request.POST['fuel_type'],
            transmission_type=request.POST['transmission_type'],
            availability=request.POST['availability'],
            vehicle_type=request.POST['vehicle_type'],
            features=request.POST['features'],
            image=image
        )
        messages.success(request, "Vehicle added successfully!")
        return redirect('user:vehicle_list')
    
    return render(request, 'admin/add_vehicle.html')

@admin_required
def update_vehicle(request, vehicle_id):
    print('called update vehicle')
    vehicle = get_object_or_404(Vehicle, id=vehicle_id)

    if request.method == "POST":
        required_fields = ['brand', 'model', 'number_plate', 'price_per_day', 'mileage', 'fuel_type', 'transmission_type', 'availability']
        
        missing_fields = [field for field in required_fields if not request.POST.get(field, '').strip()]
        if missing_fields:
            for field in missing_fields:
                messages.error(request, f"{field.replace('_', ' ').capitalize()} is required.")
            return redirect('user:vehicle_list')
        
        vehicle.brand = request.POST['brand'].strip()
        vehicle.model = request.POST['model'].strip()
        vehicle.number_plate = request.POST['number_plate'].strip()
        vehicle.price_per_day = request.POST['price_per_day']
        vehicle.mileage = request.POST['mileage']
        vehicle.fuel_type = request.POST['fuel_type']
        vehicle.transmission_type = request.POST['transmission_type']
        vehicle.availability = request.POST['availability']
        vehicle.vehicle_type=request.POST['vehicle_type'],
        vehicle.features=request.POST['features'],
        
        if 'image' in request.FILES:
            vehicle.image = request.FILES['image']

        vehicle.save()
        messages.success(request, "Vehicle updated successfully!")
        return redirect('user:vehicle_list')

    return render(request, 'admin/update_vehicle.html', {'vehicle': vehicle})

@admin_required
def delete_vehicle(request, vehicle_id):
    vehicle = get_object_or_404(Vehicle, id=vehicle_id)
    vehicle.delete()
    messages.success(request, "Vehicle deleted successfully!")
    return redirect('user:vehicle_list')

def add_spare_part(request):
    if request.method == 'POST':
        part_name = request.POST.get('part_name')
        category = request.POST.get('category')
        price = request.POST.get('price')
        stock_quantity = request.POST.get('stock_quantity')
        description = request.POST.get('description')
        image = request.FILES.get('image')
        car_compatibility = request.POST.get('car_compatibility')
        sku = request.POST.get('sku')

        SparePart.objects.create(
            part_name=part_name,
            category=category,
            price=price,
            stock_quantity=stock_quantity,
            description=description,
            image=image,
            car_compatibility=car_compatibility,
            sku=sku
        )
        return redirect('user:spare_parts_list')
    
    return render(request, 'admin/spare_parts.html', {'action': 'Add'})

@admin_required
def update_spare_part(request, part_id):
    spare_part = get_object_or_404(SparePart, id=part_id)

    if request.method == 'POST':
        spare_part.part_name = request.POST.get('part_name')
        spare_part.category = request.POST.get('category')
        spare_part.price = request.POST.get('price')
        spare_part.stock_quantity = request.POST.get('stock_quantity')
        spare_part.description = request.POST.get('description')
        spare_part.image = request.FILES.get('image', spare_part.image)
        spare_part.car_compatibility = request.POST.get('car_compatibility')
        spare_part.sku = request.POST.get('sku')
        spare_part.save()
        return redirect('user:spare_parts_list')

    return render(request, 'admin/spare_parts.html', {'spare_part': spare_part, 'action': 'Update'})


@admin_required
def delete_spare_part(request, part_id):
    spare_part = get_object_or_404(SparePart, id=part_id)
    spare_part.delete()
    return redirect('user:spare_parts_list')

@admin_required
def order_list(request):
    orders = Order.objects.all()  # Admin can see all orders
    return render(request, 'admin/order_list.html', {'orders': orders})

@admin_required
def update_order_status(request, order_id):
    order = get_object_or_404(Order, id=order_id)

    if request.method == 'POST':
        new_status = request.POST.get('order_status')
        new_payment_status = request.POST.get('payment_status')
        tracking_id = request.POST.get('tracking_id')

        if new_status:
            order.order_status = new_status
        if new_payment_status:
            order.payment_status = new_payment_status
        if tracking_id:
            order.tracking_id = tracking_id

        # If the order is being canceled by the admin, set payment status to Refunded
        if new_status == 'Canceled':
            order.payment_status = 'Refunded'

        order.save()
        messages.success(request, "Order status updated successfully.")
        return redirect('admin:order_list')

    return render(request, 'admin/update_order_status.html', {'order': order})

@admin_required
def cancel_order(request, order_id):
    order = get_object_or_404(Order, id=order_id)

    if order.order_status == 'Pending':
        order.order_status = 'Canceled'
        order.payment_status = 'Refunded'  # Update payment status to Refunded
        order.save()
        messages.success(request, "Your order has been cancelled and refunded.")
    else:
        messages.error(request, "You can only cancel pending orders.")

    return redirect('admin:order_list')

@admin_required
def refund_order(request, order_id):
    order = get_object_or_404(Order, id=order_id)

    if order.order_status == 'Canceled' and order.payment_status == 'Paid':
        order.payment_status = 'Refunded'
        order.save()
        messages.success(request, "The order has been refunded.")
    else:
        messages.error(request, "This order cannot be refunded.")

    return redirect('admin:order_list')


def admin_booking_management(request):
    bookings = Booking.objects.all().prefetch_related('images')
    context = {'bookings': bookings}
    return render(request, 'your_app/admin_booking_management.html', context)

@admin_required
def admin_booking_list(request):
    bookings = Booking.objects.all()
    return render(request, 'admin/admin_booking_list.html', {'bookings': bookings})

@admin_required
def start_booking(request, booking_id):
    booking = get_object_or_404(Booking, id=booking_id)

    if request.method == 'POST':
        otp = request.POST.get('otp')
        if otp == booking.otp:
            booking.booking_status = 'Started'
            booking.payment_status = 'Paid'
            booking.save()
            messages.success(request, "Booking started successfully. Vehicle handed over to the customer.")
        else:
            messages.error(request, "Invalid OTP. Please try again.")

    return redirect('admin:admin_booking_list')

@admin_required
def return_vehicle(request, booking_id):
    booking = get_object_or_404(Booking, id=booking_id)

    if request.method == 'POST':
        condition = request.POST.get('condition', '').strip()
        if condition:
            booking.return_status = 'Returned'
            booking.vehicle.availability = 'Available'  # Mark vehicle as available
            booking.vehicle.save()
            booking.save()
            messages.success(request, f"Vehicle returned successfully. Condition: {condition}")
        else:
            messages.error(request, "Please provide the vehicle's condition.")

    return redirect('admin:admin_booking_list')

@admin_required
def check_car(request):
    return render(request, 'client/car_damage.html')
import logging
logger = logging.getLogger(__name__)


logger = logging.getLogger(__name__)


def verify_booking(request, booking_id):
    booking = get_object_or_404(Booking, id=booking_id)
    booking_images = booking.images.all()
    
    images_data = []
    for image in booking_images:
        images_data.append({
            'front_image': image.front_image.url,
            'back_image': image.back_image.url,
            'left_image': image.left_image.url,
            'right_image': image.right_image.url,
            'verification_status': image.verification_status,
            'front_result': image.front_result or 'N/A',
            'back_result': image.back_result or 'N/A',
            'left_result': image.left_result or 'N/A',
            'right_result': image.right_result or 'N/A',
            'condition_notes': image.condition_notes or 'No notes available'
        })
    
    response_data = {
        'booking_id': booking.id,
        'images': images_data if images_data else None,
        'has_images': bool(images_data)
    }
    
    return JsonResponse(response_data)

from django.views.decorators.csrf import csrf_exempt
import json
import requests
import os
from django.http import JsonResponse
from django.conf import settings
import logging

logger = logging.getLogger(__name__)

def verify_upload_image(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            image_url = data.get('image_url')  # e.g., '/media/booking_images/a-car-accident-with-major-front-end-damage_dyJf6fZ.jpg'
            logger.info(f"Received image URL: {image_url}")

            if not image_url:
                return JsonResponse({'error': 'No image_url provided'}, status=400)

            # Construct file path
            relative_path = image_url.lstrip('/media/') if image_url.startswith('/media/') else image_url.lstrip('/')
            image_path = os.path.join(settings.MEDIA_ROOT, relative_path)
            logger.info(f"Computed image path: {image_path}")

            if not os.path.exists(image_path):
                logger.error(f"File not found: {image_path}")
                return JsonResponse({'error': f'Image file not found at {image_path}'}, status=400)

            # Read image
            with open(image_path, 'rb') as f:
                image_content = f.read()
            logger.info(f"Read {len(image_content)} bytes from {image_path}")

            # Send to Flask
            flask_api_url = 'http://127.0.0.1:8080/predict'
            response = requests.post(
                flask_api_url,
                files={'image': ('image.jpg', image_content, 'image/jpeg')}
            )
            response.raise_for_status()
            flask_response = response.json()
            logger.info(f"Flask response: {flask_response}")

            if 'error' in flask_response:
                return JsonResponse({'error': flask_response['error']}, status=400)
            return JsonResponse({
                'result_image': flask_response.get('image'),
                'prediction': flask_response.get('prediction')
            })

        except json.JSONDecodeError:
            logger.error("Invalid JSON", exc_info=True)
            return JsonResponse({'error': 'Invalid JSON in request body'}, status=400)
        except requests.exceptions.RequestException as e:
            logger.error(f"Flask API error: {str(e)}")
            return JsonResponse({'error': f'Failed to connect to Flask API: {str(e)}'}, status=500)
        except Exception as e:
            logger.error(f"Unexpected error: {str(e)}", exc_info=True)
            return JsonResponse({'error': f'Unexpected error: {str(e)}'}, status=500)

    return JsonResponse({'error': 'Only POST requests allowed'}, status=405)



def get_cached_result(request, cache_key):
    cached_data = cache.get(cache_key)
    if cached_data:
        return JsonResponse(cached_data)
    return JsonResponse({'error': 'Result not found or expired'}, status=404)

@require_POST
def upload_image(request):
    if request.method == 'POST' and request.FILES.get('image'):
        image_file = request.FILES['image']
        image_data = image_file.read()
        print(image_data)
        print(image_data)
        # Define the Flask API URL (match Flask's /predict endpoint and port)
        flask_api_url = 'http://127.0.0.1:8080/predict'

        try:
            # Send the image to Flask
            response = requests.post(flask_api_url, files={'image': image_data})
            response.raise_for_status()  # Raise exception for bad status codes
            flask_response = response.json()
            print(flask_response)
            # Translate Flask response to match HTML expectations
            if 'error' in flask_response:
                return JsonResponse({'error': flask_response['error']}, status=400)
            else:
                return JsonResponse({
                    'result_image': flask_response['image'],
                    'prediction': flask_response['prediction']
                })

        except requests.exceptions.RequestException as e:
            return JsonResponse({'error': f'Failed to connect to detection service: {str(e)}'}, status=500)

    return JsonResponse({'error': 'No image uploaded'}, status=400)

@admin_required
def view_admin_account(request):
        admin_id = request.session.get('admin_id')
        user = User.objects.get(id=admin_id, is_superuser=True)
        return render(request, 'admin/account_settings.html',{'adminData':user})

@csrf_exempt
def update_booking_image(request, booking_id):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            booking_image = BookingImage.objects.get(booking_id=booking_id)
            
            # Update fields if provided in the request
            if 'condition_notes' in data:
                booking_image.condition_notes = data['condition_notes']
            if 'front_result' in data:
                booking_image.front_result = data['front_result']
            if 'back_result' in data:
                booking_image.back_result = data['back_result']
            if 'left_result' in data:
                booking_image.left_result = data['left_result']
            if 'right_result' in data:
                booking_image.right_result = data['right_result']

            booking_image.save()
            return JsonResponse({'status': 'success'}, status=200)
        except BookingImage.DoesNotExist:
            return JsonResponse({'error': 'Booking image not found'}, status=404)
        except json.JSONDecodeError:
            return JsonResponse({'error': 'Invalid JSON'}, status=400)
        except Exception as e:
            return JsonResponse({'error': str(e)}, status=500)
    return JsonResponse({'error': 'Only POST requests allowed'}, status=405)

@require_POST
def verify_booking(request, booking_id):
    booking = get_object_or_404(Booking, id=booking_id)
    booking_images = booking.images.all()
    
    images_data = []
    for image in booking_images:
        images_data.append({
            'front_image': image.front_image.url,
            'back_image': image.back_image.url,
            'left_image': image.left_image.url,
            'right_image': image.right_image.url,
            'verification_status': image.verification_status,
            'front_result': image.front_result or 'N/A',
            'back_result': image.back_result or 'N/A',
            'left_result': image.left_result or 'N/A',
            'right_result': image.right_result or 'N/A',
            'condition_notes': image.condition_notes or 'No notes available'
        })
    
    response_data = {
        'booking_id': booking.id,
        'images': images_data if images_data else None,
        'has_images': bool(images_data)
    }
    
    return JsonResponse(response_data)

@admin_required
def update_admin_account(request):
    # Check if user_id exists in session and get the user
    admin_id = request.session.get('admin_id')
    if not admin_id:
        messages.error(request, "Please login first")
        return redirect('admin:login')

    try:
        # Get user data and verify superuser status
        user = User.objects.get(id=admin_id, is_superuser=True)
    except User.DoesNotExist:
        messages.error(request, "You don't have permission to access this page")
        return redirect('admin:admin_dashboard')

    # Handle profile update
    if request.method == 'POST' and 'update_profile' in request.POST:
        user.username = request.POST.get('username')
        user.email = request.POST.get('email')
        user.first_name = request.POST.get('first_name')
        user.last_name = request.POST.get('last_name')
        
        try:
            user.save()
            messages.success(request, "Profile updated successfully")
        except Exception as e:
            messages.error(request, "Error updating profile: " + str(e))

    # Handle password change without form
    if request.method == 'POST' and 'change_password' in request.POST:
        old_password = request.POST.get('old_password')
        new_password1 = request.POST.get('new_password1')
        new_password2 = request.POST.get('new_password2')

        # Validate password change
        if not check_password(old_password, user.password):
            messages.error(request, "Current password is incorrect")
        elif new_password1 != new_password2:
            messages.error(request, "New passwords don't match")
        elif len(new_password1) < 8:
            messages.error(request, "New password must be at least 8 characters long")
        else:
            try:
                user.password = make_password(new_password1)
                user.save()
                update_session_auth_hash(request, user)
                messages.success(request, "Password updated successfully")
            except Exception as e:
                messages.error(request, "Error updating password: " + str(e))

    # Prepare data for template
    admin_data = {
        'id': user.id,
        'username': user.username,
        'email': user.email,
        'first_name': user.first_name,
        'last_name': user.last_name,
        'date_joined': user.date_joined,
        'last_login': user.last_login,
    }

    return render(request, 'admin/account_settings.html',{'adminData':user})

@admin_required
def vehicle_reviews(request):
    # Fetch all vehicles and spare parts for dropdowns
    vehicles = Vehicle.objects.all().values('id', 'brand', 'model', 'number_plate')
    spareparts = SparePart.objects.all().values('id', 'part_name', 'category')
    
    # Get all reviews
    reviews = Review.objects.all().select_related('customer__user', 'vehicle', 'sparepart')
    
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'delete_review':
            review_id = request.POST.get('review_id')
            review = get_object_or_404(Review, id=review_id)
            review.delete()
            messages.success(request, "Review deleted successfully!")
            return redirect('admin:vehicle_reviews')
    
    context = {
        'vehicles': vehicles,
        'spareparts': spareparts,
        'reviews': reviews,
    }
    return render(request, 'admin/view_reviews.html', context)



@admin_required
def assistance_list(request):
    assistants = Assistance.objects.all()
    return render(request, 'admin/assistance.html', {'assistants': assistants, 'ROLE_CHOICES': Assistance.ROLE_CHOICES})

@admin_required
def assistance_create(request):
    if request.method == 'POST':
        try:
            name = request.POST.get('name')
            email = request.POST.get('email')
            phone = request.POST.get('phone')
            role = request.POST.get('role')
            location = request.POST.get('location')
            experience_years = request.POST.get('experience_years')
            availability = request.POST.get('availability') == 'on'

            # Server-side validation
            if not name or len(name) < 2:
                messages.error(request, "Name must be at least 2 characters long")
                return redirect('admin:assistance_list')
            
            if not email or '@' not in email:
                messages.error(request, "Please enter a valid email")
                return redirect('admin:assistance_list')
            
            if not phone or len(phone) < 10:
                messages.error(request, "Please enter a valid phone number")
                return redirect('admin:assistance_list')

            if role not in dict(Assistance.ROLE_CHOICES).keys():
                messages.error(request, "Invalid role selected")
                return redirect('admin:assistance_list')

            Assistance.objects.create(
                name=name,
                email=email,
                phone=phone,
                role=role,
                location=location,
                experience_years=int(experience_years) if experience_years else 0,
                availability=availability
            )
            messages.success(request, "Assistant created successfully!")
        except Exception as e:
            messages.error(request, f"Error creating assistant: {str(e)}")
        
        return redirect('admin:assistance_list')
    
    return HttpResponseBadRequest("Invalid request method")

@admin_required
def assistance_update(request):
    if request.method == 'POST':
        try:
            id = request.POST.get('id')
            assistant = get_object_or_404(Assistance, id=id)
            
            name = request.POST.get('name')
            email = request.POST.get('email')
            phone = request.POST.get('phone')
            role = request.POST.get('role')
            location = request.POST.get('location')
            experience_years = request.POST.get('experience_years')
            availability = request.POST.get('availability') == 'on'

            # Server-side validation
            if not name or len(name) < 2:
                messages.error(request, "Name must be at least 2 characters long")
                return redirect('admin:assistance_list')
            
            if not email or '@' not in email:
                messages.error(request, "Please enter a valid email")
                return redirect('admin:assistance_list')
            
            if not phone or len(phone) < 10:
                messages.error(request, "Please enter a valid phone number")
                return redirect('admin:assistance_list')

            if role not in dict(Assistance.ROLE_CHOICES).keys():
                messages.error(request, "Invalid role selected")
                return redirect('admin:assistance_list')

            assistant.name = name
            assistant.email = email
            assistant.phone = phone
            assistant.role = role
            assistant.location = location
            assistant.experience_years = int(experience_years) if experience_years else 0
            assistant.availability = availability
            assistant.save()
            
            messages.success(request, "Assistant updated successfully!")
        except Exception as e:
            messages.error(request, f"Error updating assistant: {str(e)}")
        
        return redirect('admin:assistance_list')
    
    return HttpResponseBadRequest("Invalid request method")

@admin_required
def assistance_delete(request):
    if request.method == 'POST':
        try:
            id = request.POST.get('id')
            assistant = get_object_or_404(Assistance, id=id)
            assistant.delete()
            messages.success(request, "Assistant deleted successfully!")
        except Exception as e:
            messages.error(request, f"Error deleting assistant: {str(e)}")
        
        return redirect('admin:assistance_list')
    
    return HttpResponseBadRequest("Invalid request method")

@admin_required
def help_request_list(request):
    help_requests = HelpRequest.objects.all().select_related('booking__customer', 'assigned_assistance').prefetch_related('messages').order_by('-created_at')
    assistances = Assistance.objects.filter(availability=True)
    return render(request, 'admin/helpdesk.html', {
        'help_requests': help_requests,
        'assistances': assistances,
        'HelpRequest': HelpRequest
    })

@admin_required
def assign_assistance(request):
    if request.method == 'POST':
        try:
            request_id = request.POST.get('request_id')
            assistance_id = request.POST.get('assistance_id')
            status = request.POST.get('status')
            message = request.POST.get('message')
            approximate_reach_time = request.POST.get('approximate_reach_time')

            help_request = get_object_or_404(HelpRequest, id=request_id)

            # Validate status
            if status not in dict(HelpRequest.STATUS_CHOICES).keys():
                messages.error(request, "Invalid status selected")
                return redirect('admin:help_request_list')

            # Handle assistance assignment
            if assistance_id:
                assistance = get_object_or_404(Assistance, id=assistance_id)
                # Allow the current assistance to be re-selected even if availability=False
                if assistance != help_request.assigned_assistance and not assistance.availability:
                    messages.error(request, "Selected assistance is not available")
                    return redirect('admin:help_request_list')
                # If a different assistance is assigned, reset previous assistance's availability
                if help_request.assigned_assistance and help_request.assigned_assistance != assistance:
                    help_request.assigned_assistance.availability = True
                    help_request.assigned_assistance.save()
                help_request.assigned_assistance = assistance
                if assistance.availability:  # Only set to False if it was True
                    assistance.availability = False
                    assistance.save()
            elif not help_request.assigned_assistance and status != 'Completed':
                messages.error(request, "Please select an assistance for non-Completed status")
                return redirect('admin:help_request_list')

            # If status is Completed, reset assistance availability
            if status == 'Completed' and help_request.assigned_assistance:
                help_request.assigned_assistance.availability = True
                help_request.assigned_assistance.save()

            help_request.status = status
            help_request.save()

            # Send message if provided
            if message and len(message.strip()) >= 5:
                HelpRequestMessage.objects.create(
                    help_request=help_request,
                    sender=request.user,
                    message=message,
                    approximate_reach_time=approximate_reach_time if approximate_reach_time else None
                )
                # Notify customer
                send_mail(
                    subject=f"Update on Help Request #{help_request.id}",
                    message=f"""
                    Dear {help_request.booking.customer.user.username},
                    Your help request has been updated:
                    Status: {help_request.status}
                    Assistance: {help_request.assigned_assistance.name if help_request.assigned_assistance else 'Not yet assigned'}
                    Estimated Reach Time: {approximate_reach_time or 'Not specified'}
                    Message: {message}
                    """,
                    from_email='noreply@yourdomain.com',
                    recipient_list=[help_request.booking.customer.user.email],
                    fail_silently=False,
                )
            elif message and len(message.strip()) < 5:
                messages.error(request, "Message must be at least 5 characters")
                return redirect('admin:help_request_list')

            messages.success(request, "Help request updated successfully!")
            return redirect('admin:help_request_list')
        except Exception as e:
            messages.error(request, f"Error updating help request: {str(e)}")
            return redirect('admin:help_request_list')
    return HttpResponseBadRequest("Invalid request method")

from django.core.mail import send_mail


@admin_required
def complete_help_request(request):
    if request.method == 'POST':
        try:
            request_id = request.POST.get('request_id')
            help_request = get_object_or_404(HelpRequest, id=request_id)
            
            # Set status to Completed and reset assistance availability
            help_request.status = 'Completed'
            if help_request.assigned_assistance:
                help_request.assigned_assistance.availability = True
                help_request.assigned_assistance.save()
            help_request.save()

            # Notify customer
            send_mail(
                subject=f"Help Request #{help_request.id} Completed",
                message=f"""
                Dear {help_request.booking.customer.user.username},
                Your help request has been marked as completed.
                Booking ID: {help_request.booking.id}
                Issue Type: {help_request.get_issue_type_display()}
                Assistance: {help_request.assigned_assistance.name if help_request.assigned_assistance else 'None'}
                Thank you for using our service.
                """,
                from_email='noreply@yourdomain.com',
                recipient_list=[help_request.booking.customer.user.email],
                fail_silently=False,
            )

            messages.success(request, "Help request marked as completed and assistance availability reset!")
            return redirect('admin:help_request_list')
        except Exception as e:
            messages.error(request, f"Error completing help request: {str(e)}")
            return redirect('admin:help_request_list')
    return HttpResponseBadRequest("Invalid request method")

@admin_required
def help_request_delete(request):
    if request.method == 'POST':
        try:
            request_id = request.POST.get('id')
            help_request = get_object_or_404(HelpRequest, id=request_id)
            if help_request.assigned_assistance:
                help_request.assigned_assistance.availability = True
                help_request.assigned_assistance.save()
            help_request.delete()
            messages.success(request, "Help request deleted successfully!")
        except Exception as e:
            messages.error(request, f"Error deleting help request: {str(e)}")
        return redirect('admin:help_request_list')
    return HttpResponseBadRequest("Invalid request method")


def get_help_request_messages(request, request_id):
    help_request = get_object_or_404(HelpRequest, id=request_id)
    messages = help_request.messages.all().order_by('created_at')
    data = [{
        'sender': message.sender.username,
        'message': message.message,
        'created_at': message.created_at.isoformat(),
        'approximate_reach_time': message.approximate_reach_time,
        'is_admin': message.sender.is_staff
    } for message in messages]
    return JsonResponse({'messages': data})


def cleaning_service_list(request):
    # Fetch bookings with return_status='Returned' and cleaning_status='Not Cleaned'
    bookings = Booking.objects.filter(
        return_status='Returned',
        cleaning_status='Not Cleaned'
    ).select_related('customer', 'vehicle').order_by('-end_date')
    cleaners = Assistance.objects.filter(role='cleaner', availability=True)
    return render(request, 'admin/cleaning_management.html', {
        'bookings': bookings,
        'cleaners': cleaners,
        'CleaningService': CleaningService
    })


def update_cleaning_service(request):
    if request.method == 'POST':
        try:
            booking_id = request.POST.get('booking_id')
            cleaner_id = request.POST.get('cleaner_id')
            status = request.POST.get('status')
            notes = request.POST.get('notes')

            booking = get_object_or_404(Booking, id=booking_id)
            cleaning_service, created = CleaningService.objects.get_or_create(
                booking=booking,
                defaults={'status': 'Pending'}
            )

            if status not in dict(CleaningService.STATUS_CHOICES).keys():
                messages.error(request, "Invalid status selected")
                return redirect('admin:cleaning_service_list')

            if cleaner_id:
                cleaner = get_object_or_404(Assistance, id=cleaner_id)
                if cleaner != cleaning_service.assigned_cleaner and not cleaner.availability:
                    messages.error(request, "Selected cleaner is not available")
                    return redirect('admin:cleaning_service_list')
                if cleaning_service.assigned_cleaner and cleaning_service.assigned_cleaner != cleaner:
                    cleaning_service.assigned_cleaner.availability = True
                    cleaning_service.assigned_cleaner.save()
                cleaning_service.assigned_cleaner = cleaner
                if cleaner.availability:
                    cleaner.availability = False
                    cleaner.save()
            elif not cleaning_service.assigned_cleaner and status != 'Completed':
                messages.error(request, "Please select a cleaner for non-Completed status")
                return redirect('admin:cleaning_service_list')

            if status == 'Completed' and cleaning_service.assigned_cleaner:
                cleaning_service.assigned_cleaner.availability = True
                cleaning_service.assigned_cleaner.save()

            cleaning_service.status = status
            cleaning_service.notes = notes
            cleaning_service.save()

            messages.success(request, "Cleaning service updated successfully!")
            return redirect('admin:cleaning_service_list')
        except Exception as e:
            messages.error(request, f"Error updating cleaning service: {str(e)}")
            return redirect('admin:cleaning_service_list')
    return HttpResponseBadRequest("Invalid request method")


def complete_cleaning_service(request):
    if request.method == 'POST':
        try:
            booking_id = request.POST.get('booking_id')
            booking = get_object_or_404(Booking, id=booking_id)
            cleaning_service, created = CleaningService.objects.get_or_create(
                booking=booking,
                defaults={'status': 'Pending'}
            )
            
            cleaning_service.status = 'Completed'
            if cleaning_service.assigned_cleaner:
                cleaning_service.assigned_cleaner.availability = True
                cleaning_service.assigned_cleaner.save()
            cleaning_service.save()

            messages.success(request, "Cleaning service marked as completed and cleaner availability reset!")
            return redirect('admin:cleaning_service_list')
        except Exception as e:
            messages.error(request, f"Error completing cleaning service: {str(e)}")
            return redirect('admin:cleaning_service_list')
    return HttpResponseBadRequest("Invalid request method")