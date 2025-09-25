#!/usr/bin/env python
"""
Script de inicialización de datos básicos para el sistema de condominios.

Este script crea:
- Grupos/roles básicos
- Usuario administrador
- Asigna permisos correspondientes

Uso:
    python data/initialize_data.py
"""

import os
import sys

# Agregar el directorio del proyecto al path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import django

# Configurar Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'condominium.settings')
django.setup()

from django.contrib.auth.models import Group, Permission
from django.contrib.auth import get_user_model
from accounts.models import Rol

def create_basic_groups():
    """Crear grupos básicos del sistema"""
    print("Creando grupos básicos...")

    grupos_data = [
        ('Administrador', 'Usuario con acceso completo al sistema'),
        ('Residente', 'Usuario residente del condominio'),
        ('Seguridad', 'Personal de seguridad'),
        ('Mantenimiento', 'Personal de mantenimiento'),
    ]

    for nombre, descripcion in grupos_data:
        group, created = Group.objects.get_or_create(name=nombre)
        if created:
            print(f"  ✓ Grupo creado: {nombre}")
        else:
            print(f"  - Grupo ya existe: {nombre}")

        # Crear rol asociado
        rol, created = Rol.objects.get_or_create(
            grupo=group,
            defaults={'descripcion': descripcion}
        )
        if created:
            print(f"  ✓ Rol creado: {nombre}")
        else:
            print(f"  - Rol ya existe: {nombre}")

def assign_admin_permissions():
    """Asignar todos los permisos al grupo Administrador"""
    print("\nAsignando permisos al grupo Administrador...")

    try:
        admin_group = Group.objects.get(name='Administrador')
        all_permissions = Permission.objects.all()

        admin_group.permissions.set(all_permissions)
        print(f"  ✓ Asignados {all_permissions.count()} permisos al grupo Administrador")

    except Group.DoesNotExist:
        print("  ✗ Error: Grupo 'Administrador' no encontrado")

def create_admin_user():
    """Crear usuario administrador"""
    print("\nConfigurando usuario administrador...")

    User = get_user_model()

    # Datos del admin
    admin_data = {
        'username': 'admin',
        'email': 'admin@condominio.com',
        'password': 'admin123',
        'first_name': 'Administrador',
        'last_name': 'Sistema',
    }

    user, created = User.objects.get_or_create(
        username=admin_data['username'],
        defaults={
            'email': admin_data['email'],
            'first_name': admin_data['first_name'],
            'last_name': admin_data['last_name'],
            'is_staff': True,
            'is_superuser': True,
        }
    )

    if created:
        user.set_password(admin_data['password'])
        user.save()
        print(f"  ✓ Usuario admin creado: {admin_data['username']}")
    else:
        # Asegurar que tenga contraseña correcta si no la tiene
        if not user.check_password(admin_data['password']):
            user.set_password(admin_data['password'])
            user.save()
            print(f"  ✓ Contraseña actualizada para usuario: {admin_data['username']}")
        else:
            print(f"  - Usuario admin ya existe: {admin_data['username']}")

    # Asignar al grupo Administrador
    try:
        admin_group = Group.objects.get(name='Administrador')
        user.groups.add(admin_group)
        print(f"  ✓ Usuario asignado al grupo Administrador")
    except Group.DoesNotExist:
        print("  ✗ Error: Grupo 'Administrador' no encontrado")

def main():
    """Función principal"""
    print("🚀 Inicializando datos básicos del sistema de condominios")
    print("=" * 60)

    try:
        create_basic_groups()
        assign_admin_permissions()
        create_admin_user()

        print("\n" + "=" * 60)
        print("✅ Inicialización completada exitosamente!")
        print("\n📋 Resumen:")
        print("   - Grupos creados: Administrador, Residente, Seguridad, Mantenimiento")
        print("   - Usuario admin: admin / admin@condominio.com / admin123")
        print("   - Todos los permisos asignados al grupo Administrador")
        print("\n⚠️  IMPORTANTE: Cambia la contraseña del admin en producción!")

    except Exception as e:
        print(f"\n❌ Error durante la inicialización: {e}")
        sys.exit(1)

if __name__ == '__main__':
    main()