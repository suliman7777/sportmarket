from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.contrib.auth.mixins import LoginRequiredMixin

from .models import Profile


def user_role(user):
    if not user.is_authenticated:
        return None
    profile, _ = Profile.objects.get_or_create(
        user=user, defaults={"role": Profile.ADMIN if user.is_superuser else Profile.CUSTOMER})
    return profile.role


def role_required(*roles):
    """Пускает только пользователей с указанными ролями (иначе — страница 403)."""
    def decorator(view):
        @login_required
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if user_role(request.user) not in roles:
                raise PermissionDenied
            return view(request, *args, **kwargs)
        return wrapper
    return decorator


class RoleMixin(LoginRequiredMixin):
    roles = ()

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and user_role(request.user) not in self.roles:
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)


STAFF = (Profile.MANAGER, Profile.ADMIN)
