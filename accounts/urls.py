"""
URL configuration for accounts app
"""
from django.urls import path
from . import views

urlpatterns = [
    path('register/', views.register_user, name='register'),
    path('login/', views.login_user, name='login'),
    path('logout/', views.logout_user, name='logout'),
    path('me/', views.get_current_user, name='current_user'),
    path('profile/update/', views.update_profile, name='update_profile'),
    path('password/change/', views.change_password, name='change_password'),
    path('account/delete/', views.delete_account, name='delete_account'),
    path('status/', views.check_auth_status, name='auth_status'),
    
    # Email verification
    path('email/send-verification/', views.send_verification_email, name='send_verification'),
    path('email/verify/<str:token>/', views.verify_email, name='verify_email'),
    
    # Password reset
    path('password/reset/request/', views.request_password_reset, name='request_password_reset'),
    path('password/reset/<str:token>/', views.reset_password, name='reset_password'),
]
