from .decorators import user_role
from .services import cart_count


def shop_context(request):
    return {"role": user_role(request.user), "cart_count": cart_count(request)}
