"""
Authentication API Views
Handles user registration, login, logout, and profile management
"""
from rest_framework import status, viewsets
from rest_framework.decorators import api_view, permission_classes, action
from rest_framework.response import Response
from rest_framework.permissions import AllowAny, IsAuthenticated
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.conf import settings
from django.utils import timezone
from datetime import timedelta
from .models import UserProfile, PasswordResetToken
from .serializers import UserSerializer, UserProfileSerializer, RegisterSerializer
import uuid


@api_view(['POST'])
@permission_classes([AllowAny])
def register_user(request):
    """
    Register a new user account
    """
    serializer = RegisterSerializer(data=request.data)
    
    if serializer.is_valid():
        # Validate password
        password = serializer.validated_data['password']
        try:
            validate_password(password)
        except ValidationError as e:
            return Response({
                'error': 'Password validation failed',
                'details': list(e.messages)
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # Create user
        user = User.objects.create_user(
            username=serializer.validated_data['username'],
            email=serializer.validated_data['email'],
            password=password,
            first_name=serializer.validated_data.get('first_name', ''),
            last_name=serializer.validated_data.get('last_name', '')
        )
        
        # Create user profile
        UserProfile.objects.create(
            user=user,
            phone=serializer.validated_data.get('phone', ''),
            organization=serializer.validated_data.get('organization', '')
        )
        
        # Auto-login after registration
        login(request, user)
        
        return Response({
            'message': 'User registered successfully',
            'user': UserSerializer(user).data
        }, status=status.HTTP_201_CREATED)
    
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['POST'])
@permission_classes([AllowAny])
def login_user(request):
    """
    Login user with username/email and password
    """
    username = request.data.get('username')
    password = request.data.get('password')
    remember_me = request.data.get('remember_me', False)
    
    if not username or not password:
        return Response({
            'error': 'Username and password are required'
        }, status=status.HTTP_400_BAD_REQUEST)
    
    # Try to authenticate with username or email
    user = authenticate(request, username=username, password=password)
    
    if not user:
        # Try authenticating with email
        try:
            user_obj = User.objects.get(email=username)
            user = authenticate(request, username=user_obj.username, password=password)
        except User.DoesNotExist:
            pass
    
    if user is not None:
        login(request, user)
        
        # Set session expiry
        if not remember_me:
            request.session.set_expiry(0)  # Browser close
        else:
            request.session.set_expiry(1209600)  # 2 weeks
        
        return Response({
            'message': 'Login successful',
            'user': UserSerializer(user).data
        }, status=status.HTTP_200_OK)
    else:
        return Response({
            'error': 'Invalid credentials'
        }, status=status.HTTP_401_UNAUTHORIZED)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def logout_user(request):
    """
    Logout current user
    """
    logout(request)
    return Response({
        'message': 'Logout successful'
    }, status=status.HTTP_200_OK)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_current_user(request):
    """
    Get current authenticated user's data
    """
    return Response({
        'user': UserSerializer(request.user).data
    }, status=status.HTTP_200_OK)


@api_view(['PUT', 'PATCH'])
@permission_classes([IsAuthenticated])
def update_profile(request):
    """
    Update user profile
    """
    user = request.user
    profile = user.profile
    
    # Update user fields
    user.first_name = request.data.get('first_name', user.first_name)
    user.last_name = request.data.get('last_name', user.last_name)
    user.email = request.data.get('email', user.email)
    
    # Update profile fields
    profile.phone = request.data.get('phone', profile.phone)
    profile.organization = request.data.get('organization', profile.organization)
    
    # Handle profile picture upload
    if 'profile_picture' in request.FILES:
        profile.profile_picture = request.FILES['profile_picture']
    
    user.save()
    profile.save()
    
    return Response({
        'message': 'Profile updated successfully',
        'user': UserSerializer(user).data
    }, status=status.HTTP_200_OK)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def change_password(request):
    """
    Change user password
    """
    user = request.user
    old_password = request.data.get('old_password')
    new_password = request.data.get('new_password')
    
    if not old_password or not new_password:
        return Response({
            'error': 'Both old and new passwords are required'
        }, status=status.HTTP_400_BAD_REQUEST)
    
    # Verify old password
    if not user.check_password(old_password):
        return Response({
            'error': 'Old password is incorrect'
        }, status=status.HTTP_400_BAD_REQUEST)
    
    # Validate new password
    try:
        validate_password(new_password, user)
    except ValidationError as e:
        return Response({
            'error': 'Password validation failed',
            'details': list(e.messages)
        }, status=status.HTTP_400_BAD_REQUEST)
    
    # Set new password
    user.set_password(new_password)
    user.save()
    
    return Response({
        'message': 'Password changed successfully'
    }, status=status.HTTP_200_OK)


@api_view(['DELETE'])
@permission_classes([IsAuthenticated])
def delete_account(request):
    """
    Permanently delete user account and all associated data
    Requires password confirmation for security
    """
    user = request.user
    password = request.data.get('password')
    
    if not password:
        return Response({
            'error': 'Password is required to delete account'
        }, status=status.HTTP_400_BAD_REQUEST)
    
    # Verify password
    if not user.check_password(password):
        return Response({
            'error': 'Incorrect password'
        }, status=status.HTTP_400_BAD_REQUEST)
    
    # Get user email for confirmation email (before deletion)
    user_email = user.email
    username = user.username
    
    # Delete user and all related data
    # This will cascade delete:
    # - UserProfile (CASCADE)
    # - Videos (CASCADE)
    # - Detections (CASCADE)
    # - LiveSessions (CASCADE)
    # - Notifications (CASCADE)
    # - PasswordResetTokens (CASCADE)
    user.delete()
    
    # Send confirmation email (optional)
    try:
        send_mail(
            'Account Deleted - IVSS',
            f'Hello {username},\n\nYour account and all associated data have been permanently deleted from our system.\n\nThis action cannot be undone.\n\nIf you did not request this deletion, please contact our support team immediately.\n\nBest regards,\nIVSS Team',
            settings.DEFAULT_FROM_EMAIL,
            [user_email],
            fail_silently=True
        )
    except Exception as e:
        # Log error but don't fail the request
        print(f"Failed to send deletion confirmation email: {e}")
    
    return Response({
        'message': 'Account and all associated data have been permanently deleted'
    }, status=status.HTTP_200_OK)


@api_view(['GET'])
@permission_classes([AllowAny])
def check_auth_status(request):
    """
    Check if user is authenticated
    """
    if request.user.is_authenticated:
        return Response({
            'authenticated': True,
            'user': UserSerializer(request.user).data
        })
    else:
        return Response({
            'authenticated': False
        })


@api_view(['POST'])
@permission_classes([AllowAny])
def send_verification_email(request):
    """
    Send email verification link
    """
    email = request.data.get('email')
    
    try:
        user = User.objects.get(email=email)
        profile = user.profile
        
        # Generate verification token
        verification_token = str(uuid.uuid4())
        profile.email_verification_token = verification_token
        profile.email_verification_sent_at = timezone.now()
        profile.save()
        
        # Build verification URL
        verification_url = f"{request.scheme}://{request.get_host()}/verify-email/{verification_token}/"
        
        # Send email
        send_mail(
            subject='Verify your IVSS account',
            message=f'Please click the link to verify your email: {verification_url}',
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[email],
            fail_silently=False,
        )
        
        return Response({
            'message': 'Verification email sent successfully'
        }, status=status.HTTP_200_OK)
        
    except User.DoesNotExist:
        return Response({
            'error': 'User with this email not found'
        }, status=status.HTTP_404_NOT_FOUND)


@api_view(['GET'])
@permission_classes([AllowAny])
def verify_email(request, token):
    """
    Verify email with token
    """
    try:
        profile = UserProfile.objects.get(email_verification_token=token)
        
        # Check if token is expired (24 hours)
        if profile.email_verification_sent_at:
            expiry_time = profile.email_verification_sent_at + timedelta(hours=settings.EMAIL_VERIFICATION_EXPIRY_HOURS)
            if timezone.now() > expiry_time:
                return Response({
                    'error': 'Verification link has expired'
                }, status=status.HTTP_400_BAD_REQUEST)
        
        # Mark email as verified
        profile.email_verified = True
        profile.email_verification_token = None
        profile.save()
        
        return Response({
            'message': 'Email verified successfully'
        }, status=status.HTTP_200_OK)
        
    except UserProfile.DoesNotExist:
        return Response({
            'error': 'Invalid verification token'
        }, status=status.HTTP_400_BAD_REQUEST)


@api_view(['POST'])
@permission_classes([AllowAny])
def request_password_reset(request):
    """
    Request password reset email
    """
    email = request.data.get('email')
    
    try:
        user = User.objects.get(email=email)
        
        # Generate reset token
        reset_token = str(uuid.uuid4())
        expires_at = timezone.now() + timedelta(seconds=settings.PASSWORD_RESET_TIMEOUT)
        
        PasswordResetToken.objects.create(
            user=user,
            token=reset_token,
            expires_at=expires_at
        )
        
        # Build reset URL
        reset_url = f"{request.scheme}://{request.get_host()}/reset-password/{reset_token}/"
        
        # Send email
        send_mail(
            subject='Reset your IVSS password',
            message=f'Click the link to reset your password: {reset_url}\n\nThis link expires in 1 hour.',
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[email],
            fail_silently=False,
        )
        
        return Response({
            'message': 'Password reset email sent successfully'
        }, status=status.HTTP_200_OK)
        
    except User.DoesNotExist:
        # Don't reveal if email exists or not (security)
        return Response({
            'message': 'If an account with that email exists, a password reset link has been sent.'
        }, status=status.HTTP_200_OK)


@api_view(['POST'])
@permission_classes([AllowAny])
def reset_password(request, token):
    """
    Reset password with token
    """
    new_password = request.data.get('new_password')
    confirm_password = request.data.get('confirm_password')
    
    if not new_password or not confirm_password:
        return Response({
            'error': 'Both password fields are required'
        }, status=status.HTTP_400_BAD_REQUEST)
    
    if new_password != confirm_password:
        return Response({
            'error': 'Passwords do not match'
        }, status=status.HTTP_400_BAD_REQUEST)
    
    try:
        reset_token_obj = PasswordResetToken.objects.get(token=token)
        
        if not reset_token_obj.is_valid():
            return Response({
                'error': 'Reset link has expired or been used'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # Validate new password
        user = reset_token_obj.user
        try:
            validate_password(new_password, user)
        except ValidationError as e:
            return Response({
                'error': 'Password validation failed',
                'details': list(e.messages)
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # Set new password
        user.set_password(new_password)
        user.save()
        
        # Mark token as used
        reset_token_obj.used = True
        reset_token_obj.save()
        
        return Response({
            'message': 'Password reset successfully'
        }, status=status.HTTP_200_OK)
        
    except PasswordResetToken.DoesNotExist:
        return Response({
            'error': 'Invalid reset token'
        }, status=status.HTTP_400_BAD_REQUEST)
