# Datos Básicos del Sistema

Esta carpeta contiene los datos iniciales y fixtures para el sistema de gestión de condominios.

## Archivos

- `fixtures/initial_data.json`: Contiene los grupos/roles básicos del sistema
- `fixtures/groups.json`: Backup de grupos (puede estar vacío inicialmente)

## Grupos/Roles Iniciales

1. **Administrador**: Tiene todos los permisos del sistema
2. **Residente**: Para usuarios residentes del condominio
3. **Seguridad**: Para personal de seguridad
4. **Mantenimiento**: Para personal de mantenimiento

## Usuario Admin

- **Username**: admin
- **Email**: admin@condominio.com
- **Password**: admin123 (¡CAMBIAR EN PRODUCCIÓN!)
- **Rol**: Administrador (todos los permisos)

## Cómo Cargar los Datos

Para cargar los datos iniciales en una instalación nueva:

```bash
# Cargar fixtures
python manage.py loaddata data/fixtures/initial_data.json

# Crear superusuario (si no existe)
python manage.py createsuperuser --username admin --email admin@condominio.com
```

## Notas de Seguridad

⚠️ **IMPORTANTE**: Cambia la contraseña del usuario admin inmediatamente después de la instalación inicial.

```bash
# En el shell de Django
from django.contrib.auth import get_user_model
User = get_user_model()
admin = User.objects.get(username='admin')
admin.set_password('NuevaContraseñaSegura123!')
admin.save()
```

## Desarrollo

Para recrear los fixtures después de cambios:

```bash
# Crear grupos y roles básicos
python manage.py shell -c "
from django.contrib.auth.models import Group
from accounts.models import Rol

grupos = ['Administrador', 'Residente', 'Seguridad', 'Mantenimiento']
for nombre in grupos:
    group, created = Group.objects.get_or_create(name=nombre)
    Rol.objects.get_or_create(grupo=group, defaults={'descripcion': f'Rol de {nombre}'})
"

# Exportar fixtures
python manage.py dumpdata auth.group accounts.rol --indent 2 > data/fixtures/initial_data.json
```