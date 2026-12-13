"""Accounts: registration (ПР 10), session login for the website, JWT for API clients (ПР 11), profile."""
from django.contrib.auth import authenticate, get_user_model, login, logout
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from rest_framework import permissions, serializers, status
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.views import TokenObtainPairView

from .errors import error_response
from .roles import ORGANIZER, VISITOR, role_of, set_role

User = get_user_model()


def user_payload(user):
    return {'id': user.id, 'username': user.username, 'name': user.get_full_name() or user.username,
            'email': user.email, 'role': role_of(user)}


class RegisterSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(max_length=128, write_only=True, trim_whitespace=False)
    name = serializers.CharField(max_length=150, required=False, allow_blank=True, default='')
    # Anyone may sign up as a visitor or an organizer; administrators are appointed in /admin/.
    role = serializers.ChoiceField(choices=[VISITOR, ORGANIZER], required=False, default=VISITOR,
                                   error_messages={'invalid_choice': 'Роль: visitor или organizer'})

    def validate_username(self, value):
        User.username_validator(value)
        if User.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError('Это имя уже занято')
        return value

    def validate_email(self, value):
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError('Этот email уже зарегистрирован')
        return value.lower()

    def validate(self, attrs):
        probe = User(username=attrs['username'], email=attrs['email'], first_name=attrs['name'])
        try:
            validate_password(attrs['password'], probe)
        except DjangoValidationError as err:
            raise serializers.ValidationError({'password': list(err.messages)})
        return attrs


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(max_length=128, trim_whitespace=False)


class _AuthView(APIView):
    """DRF skips CSRF for anonymous requests, so login/register enforce it explicitly."""

    permission_classes = [permissions.AllowAny]
    throttle_scope = 'auth'
    throttle_classes = [ScopedRateThrottle]

    @method_decorator(csrf_protect)
    def dispatch(self, *args, **kwargs):
        return super().dispatch(*args, **kwargs)


class RegisterView(_AuthView):
    def post(self, request):
        ser = RegisterSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        try:
            with transaction.atomic():
                user = User.objects.create_user(username=d['username'], email=d['email'], password=d['password'],
                                                first_name=d['name'].strip())
                set_role(user, d['role'])
        except IntegrityError:
            msg = 'Это имя уже занято'
            return error_response(400, 'validation_error', msg, errors={'username': [msg]})
        login(request, user)
        return Response({'user': user_payload(user)}, status=status.HTTP_201_CREATED)


class LoginView(_AuthView):
    def post(self, request):
        ser = LoginSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        match = User.objects.filter(username__iexact=d['username']).values_list('username', flat=True).first()
        user = authenticate(request, username=match or d['username'], password=d['password'])
        if user is None:
            return error_response(400, 'invalid_credentials', 'Неверный логин или пароль')
        login(request, user)
        return Response({'user': user_payload(user)})


class LogoutView(APIView):
    permission_classes = [permissions.AllowAny]

    @method_decorator(csrf_protect)
    def dispatch(self, *args, **kwargs):
        return super().dispatch(*args, **kwargs)

    def post(self, request):
        logout(request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    permission_classes = [permissions.AllowAny]

    @method_decorator(ensure_csrf_cookie)
    def get(self, request):
        if not request.user.is_authenticated:
            return Response({'authenticated': False})
        return Response({'authenticated': True, 'user': user_payload(request.user)})


class ProfileView(APIView):
    """GET /api/profile/ — the current user; 401 without a valid token or session (ПР 10–11)."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        user = request.user
        return Response({**user_payload(user), 'groups': sorted(g.name for g in user.groups.all()),
                         'date_joined': user.date_joined})


class CaseInsensitiveTokenSerializer(TokenObtainPairSerializer):
    """Logins ignore letter case everywhere, for JWT as for the website."""

    def validate(self, attrs):
        field = self.username_field
        match = User.objects.filter(**{f'{field}__iexact': attrs.get(field, '')}).values_list(field, flat=True).first()
        if match:
            attrs[field] = match
        data = super().validate(attrs)
        data['user'] = user_payload(self.user)
        return data


class TokenView(TokenObtainPairView):
    """POST /api/token/ {username, password} -> {access, refresh, user}. Rate-limited like the login form."""

    serializer_class = CaseInsensitiveTokenSerializer
    throttle_scope = 'auth'
    throttle_classes = [ScopedRateThrottle]
