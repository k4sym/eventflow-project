from django.urls import path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenRefreshView, TokenVerifyView

from . import auth_views, views

router = DefaultRouter()
router.register('events', views.EventViewSet, basename='event')
router.register('categories', views.CategoryViewSet, basename='category')

urlpatterns = [
    path('orders/', views.OrderCreateView.as_view(), name='orders'),
    path('tickets/', views.MyTicketsView.as_view(), name='tickets'),
    # JWT (ПР 11)
    path('token/', auth_views.TokenView.as_view(), name='token'),
    path('token/refresh/', TokenRefreshView.as_view(), name='token-refresh'),
    path('token/verify/', TokenVerifyView.as_view(), name='token-verify'),
    path('profile/', auth_views.ProfileView.as_view(), name='profile'),
    # Session auth for the website
    path('auth/register/', auth_views.RegisterView.as_view(), name='register'),
    path('auth/login/', auth_views.LoginView.as_view(), name='login'),
    path('auth/logout/', auth_views.LogoutView.as_view(), name='logout'),
    path('auth/me/', auth_views.MeView.as_view(), name='me'),
    *router.urls,
]
