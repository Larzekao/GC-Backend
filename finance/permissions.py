from django.contrib.auth.models import Group


def user_in_tesoreria(user):
    """Return True if the user belongs to the 'Tesoreria' group, is admin, or is staff.

    This is a small helper to centralize the membership check so views
    can enforce group-based permissions for confirming payments.
    """
    if not user or not user.is_authenticated:
        return False
    
    # Permitir a superusuarios y staff
    if user.is_superuser or user.is_staff:
        return True
    
    try:
        # También permitir a usuarios del grupo Tesorería
        return user.groups.filter(name__iexact='tesoreria').exists()
    except Exception:
        return False


def can_confirm_payments(user):
    """Return True if the user can confirm payments.
    
    Users who can confirm payments:
    - Superusers (administrators)
    - Staff users 
    - Users in 'Tesoreria' group
    - Users in 'Administrador' group
    """
    if not user or not user.is_authenticated:
        return False
    
    # Permitir a superusuarios y staff
    if user.is_superuser or user.is_staff:
        return True
    
    try:
        # Permitir a usuarios de los grupos Tesorería y Administrador
        # Verificar tanto el nombre exacto como insensible a mayúsculas
        return (
            user.groups.filter(name__in=['Tesoreria', 'Administrador']).exists() or
            user.groups.filter(name__iexact='tesoreria').exists() or
            user.groups.filter(name__iexact='administrador').exists()
        )
    except Exception:
        return False
