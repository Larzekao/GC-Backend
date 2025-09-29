from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.utils import timezone
from django.utils.crypto import get_random_string
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.conf import settings
from rest_framework import viewsets, status
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.filters import SearchFilter, OrderingFilter
from datetime import timedelta

from . import models, serializers, permissions
from .models import BitacoraManager
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated, AllowAny
from django.shortcuts import get_object_or_404
from rest_framework import status
from .serializers_auth import CustomTokenObtainPairSerializer

Usuario = get_user_model()


class RolViewSet(viewsets.ModelViewSet):
    """ViewSet para gestión de roles"""
    queryset = models.Rol.objects.all().select_related('grupo')
    serializer_class = serializers.RolSerializer
    permission_classes = [permissions.IsAdmin]
    filter_backends = [SearchFilter, OrderingFilter]
    search_fields = ['grupo__name', 'descripcion']
    ordering_fields = ['grupo__name', 'descripcion']
    ordering = ['grupo__name']

    def perform_create(self, serializer):
        """Crear rol con registro en bitácora"""
        rol = serializer.save()
        BitacoraManager.log_create(
            user=self.request.user,
            model_name='Rol',
            obj=rol,
            description=f"Creó rol: {rol.nombre}",
            ip_address=self.get_client_ip(),
            user_agent=self.request.META.get('HTTP_USER_AGENT', ''),
            url=self.request.path,
            method=self.request.method
        )

    def perform_update(self, serializer):
        """Actualizar rol con registro en bitácora"""
        old_data = BitacoraManager._serialize_object(serializer.instance)
        rol = serializer.save()
        BitacoraManager.log_update(
            user=self.request.user,
            model_name='Rol',
            obj=rol,
            old_data=old_data,
            description=f"Actualizó rol: {rol.nombre}",
            ip_address=self.get_client_ip(),
            user_agent=self.request.META.get('HTTP_USER_AGENT', ''),
            url=self.request.path,
            method=self.request.method
        )

    def perform_destroy(self, instance):
        """Eliminar rol con registro en bitácora"""
        BitacoraManager.log_delete(
            user=self.request.user,
            model_name='Rol',
            obj_id=str(instance.pk),
            obj_str=str(instance),
            description=f"Eliminó rol: {instance.nombre}",
            ip_address=self.get_client_ip(),
            user_agent=self.request.META.get('HTTP_USER_AGENT', ''),
            url=self.request.path,
            method=self.request.method
        )
        instance.delete()

    @action(detail=True, methods=['post'], permission_classes=[permissions.IsAdmin])
    def agregar_permiso(self, request, pk=None):
        """Agregar un permiso a un rol"""
        rol = self.get_object()
        permiso_id = request.data.get('permiso_id')

        if not permiso_id:
            return Response(
                {'error': 'Se requiere permiso_id'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            permiso = Permission.objects.get(id=permiso_id)
            rol.agregar_permiso(permiso)

            # Registrar en bitácora
            BitacoraManager.log_update(
                user=request.user,
                model_name='Rol',
                obj=rol,
                old_data={'permisos': [p.id for p in rol.permisos.all() if p.id != permiso_id]},
                description=f"Agregó permiso '{permiso.name}' al rol: {rol.nombre}",
                ip_address=self.get_client_ip(),
                user_agent=request.META.get('HTTP_USER_AGENT', ''),
                url=request.path,
                method=request.method
            )

            serializer = self.get_serializer(rol)
            return Response(serializer.data)

        except Permission.DoesNotExist:
            return Response(
                {'error': 'Permiso no encontrado'},
                status=status.HTTP_404_NOT_FOUND
            )

    @action(detail=True, methods=['post'], permission_classes=[permissions.IsAdmin])
    def quitar_permiso(self, request, pk=None):
        """Quitar un permiso de un rol"""
        rol = self.get_object()
        permiso_id = request.data.get('permiso_id')

        if not permiso_id:
            return Response(
                {'error': 'Se requiere permiso_id'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            permiso = Permission.objects.get(id=permiso_id)
            rol.quitar_permiso(permiso)

            # Registrar en bitácora
            BitacoraManager.log_update(
                user=request.user,
                model_name='Rol',
                obj=rol,
                old_data={'permisos': [p.id for p in rol.permisos.all()] + [permiso_id]},
                description=f"Quitó permiso '{permiso.name}' del rol: {rol.nombre}",
                ip_address=self.get_client_ip(),
                user_agent=request.META.get('HTTP_USER_AGENT', ''),
                url=request.path,
                method=request.method
            )

            serializer = self.get_serializer(rol)
            return Response(serializer.data)

        except Permission.DoesNotExist:
            return Response(
                {'error': 'Permiso no encontrado'},
                status=status.HTTP_404_NOT_FOUND
            )

    @action(detail=False, methods=['get'], permission_classes=[permissions.IsAdmin])
    def permisos_disponibles(self, request):
        """Listar todos los permisos disponibles en el sistema"""
        permisos = Permission.objects.all().order_by('content_type__app_label', 'content_type__model', 'codename')
        data = []
        for permiso in permisos:
            data.append({
                'id': permiso.id,
                'name': permiso.name,
                'codename': permiso.codename,
                'app_label': permiso.content_type.app_label,
                'model': permiso.content_type.model,
                'content_type_id': permiso.content_type_id
            })
        return Response(data)

    @action(detail=True, methods=['get'], permission_classes=[permissions.IsAdmin])
    def permisos(self, request, pk=None):
        """Obtener los permisos de un rol específico"""
        rol = self.get_object()
        permisos = rol.grupo.permissions.select_related('content_type').all()
        data = []
        for permiso in permisos:
            data.append({
                'id': permiso.id,
                'name': permiso.name,
                'codename': permiso.codename,
                'content_type': permiso.content_type.model,
                'app_label': permiso.content_type.app_label,
                'model': permiso.content_type.model,
                'content_type_id': permiso.content_type_id
            })
        return Response(data)

    def get_client_ip(self):
        """Obtener la IP del cliente desde la request"""
        x_forwarded_for = self.request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = self.request.META.get('REMOTE_ADDR')
        return ip


class UsuarioViewSet(viewsets.ModelViewSet):
    """ViewSet para gestión completa de usuarios - CRUD completo"""
    queryset = Usuario.objects.select_related().prefetch_related('groups').all()
    permission_classes = [permissions.IsAdmin]
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['is_active', 'is_staff', 'is_superuser', 'groups']
    search_fields = ['username', 'email', 'first_name', 'last_name', 'telefono']
    ordering_fields = ['username', 'email', 'date_joined', 'last_login']
    ordering = ['username']

    def get_serializer_class(self):
        if self.action == 'create':
            return serializers.UsuarioCreateSerializer
        elif self.action in ['retrieve', 'update', 'partial_update']:
            return serializers.UsuarioSerializer
        return serializers.UsuarioSerializer

    def get_queryset(self):
        """Filtrar queryset según permisos del usuario"""
        queryset = super().get_queryset()
        user = self.request.user

        # Los administradores pueden ver todos los usuarios
        if user.is_staff or user.is_superuser or user.groups.filter(name='ADMIN').exists():
            return queryset

        # Los usuarios normales solo pueden ver su propio perfil
        return queryset.filter(id=user.id)

    def perform_create(self, serializer):
        """Crear usuario con validaciones adicionales"""
        user = serializer.save()
        # Registrar en bitácora
        BitacoraManager.log_create(
            user=self.request.user,
            model_name='Usuario',
            obj=user,
            description=f"Creó nuevo usuario: {user.username}",
            ip_address=self.get_client_ip(),
            user_agent=self.request.META.get('HTTP_USER_AGENT', ''),
            url=self.request.path,
            method=self.request.method
        )
        # Aquí podríamos enviar email de bienvenida, notificaciones, etc.
        return user

    def perform_update(self, serializer):
        """Actualizar usuario con validaciones adicionales"""
        # Capturar datos anteriores para bitácora
        old_data = BitacoraManager._serialize_object(serializer.instance)
        user = serializer.save()
        # Registrar en bitácora
        BitacoraManager.log_update(
            user=self.request.user,
            model_name='Usuario',
            obj=user,
            old_data=old_data,
            description=f"Actualizó usuario: {user.username}",
            ip_address=self.get_client_ip(),
            user_agent=self.request.META.get('HTTP_USER_AGENT', ''),
            url=self.request.path,
            method=self.request.method
        )
        # Aquí podríamos enviar notificaciones de cambio, etc.
        return user

    def perform_destroy(self, instance):
        """Eliminar usuario con validaciones de seguridad"""
        # No permitir eliminar el último superusuario
        if instance.is_superuser and Usuario.objects.filter(is_superuser=True).count() <= 1:
            raise serializers.ValidationError("No se puede eliminar el último superusuario del sistema")

        # Capturar datos anteriores para bitácora
        old_data = BitacoraManager._serialize_object(instance)

        # Soft delete: desactivar en lugar de eliminar físicamente
        instance.is_active = False
        instance.save()

        # Registrar en bitácora
        BitacoraManager.log_update(
            user=self.request.user,
            model_name='Usuario',
            obj=instance,
            old_data=old_data,
            description=f"Desactivó usuario: {instance.username}",
            ip_address=self.get_client_ip(),
            user_agent=self.request.META.get('HTTP_USER_AGENT', ''),
            url=self.request.path,
            method=self.request.method
        )
        # No llamamos a super().perform_destroy(instance) para evitar eliminación física

    def create(self, request, *args, **kwargs):
        """Crear nuevo usuario"""
        try:
            response = super().create(request, *args, **kwargs)
            return Response({
                'message': 'Usuario creado exitosamente',
                'data': response.data
            }, status=status.HTTP_201_CREATED)
        except Exception as e:
            return Response({
                'error': 'Error al crear usuario',
                'details': str(e)
            }, status=status.HTTP_400_BAD_REQUEST)

    def update(self, request, *args, **kwargs):
        """Actualizar usuario existente"""
        try:
            response = super().update(request, *args, **kwargs)
            return Response({
                'message': 'Usuario actualizado exitosamente',
                'data': response.data
            })
        except Exception as e:
            return Response({
                'error': 'Error al actualizar usuario',
                'details': str(e)
            }, status=status.HTTP_400_BAD_REQUEST)

    def destroy(self, request, *args, **kwargs):
        """Eliminar/desactivar usuario"""
        try:
            instance = self.get_object()
            self.perform_destroy(instance)
            return Response({
                'message': f'Usuario {instance.username} ha sido desactivado exitosamente'
            }, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({
                'error': 'Error al eliminar usuario',
                'details': str(e)
            }, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=['get'], permission_classes=[IsAuthenticated])
    def me(self, request):
        """Obtener información del usuario actual"""
        serializer = serializers.UsuarioProfileSerializer(request.user)
        return Response(serializer.data)

    @action(detail=True, methods=['post'], permission_classes=[permissions.IsAdmin])
    def activate(self, request, pk=None):
        """Activar usuario"""
        try:
            user = self.get_object()
            # Capturar datos anteriores
            old_data = BitacoraManager._serialize_object(user)
            user.is_active = True
            user.save()
            serializer = self.get_serializer(user)

            # Registrar en bitácora
            BitacoraManager.log_update(
                user=request.user,
                model_name='Usuario',
                obj=user,
                old_data=old_data,
                description=f"Activó usuario: {user.username}",
                ip_address=self.get_client_ip(),
                user_agent=request.META.get('HTTP_USER_AGENT', ''),
                url=request.path,
                method=request.method
            )

            return Response({
                'message': f'Usuario {user.username} activado exitosamente',
                'data': serializer.data
            })
        except Exception as e:
            return Response({
                'error': 'Error al activar usuario',
                'details': str(e)
            }, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=['post'], permission_classes=[permissions.IsAdmin])
    def deactivate(self, request, pk=None):
        """Desactivar usuario"""
        try:
            user = self.get_object()
            # Capturar datos anteriores
            old_data = BitacoraManager._serialize_object(user)
            user.is_active = False
            user.save()
            serializer = self.get_serializer(user)

            # Registrar en bitácora
            BitacoraManager.log_update(
                user=request.user,
                model_name='Usuario',
                obj=user,
                old_data=old_data,
                description=f"Desactivó usuario: {user.username}",
                ip_address=self.get_client_ip(),
                user_agent=request.META.get('HTTP_USER_AGENT', ''),
                url=request.path,
                method=request.method
            )

            return Response({
                'message': f'Usuario {user.username} desactivado exitosamente',
                'data': serializer.data
            })
        except Exception as e:
            return Response({
                'error': 'Error al desactivar usuario',
                'details': str(e)
            }, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=['post'], permission_classes=[permissions.IsAdmin])
    def make_staff(self, request, pk=None):
        """Convertir usuario en staff"""
        try:
            user = self.get_object()
            # Capturar datos anteriores
            old_data = BitacoraManager._serialize_object(user)
            user.is_staff = True
            user.save()
            serializer = self.get_serializer(user)

            # Registrar en bitácora
            BitacoraManager.log_update(
                user=request.user,
                model_name='Usuario',
                obj=user,
                old_data=old_data,
                description=f"Convirtió a staff: {user.username}",
                ip_address=self.get_client_ip(),
                user_agent=request.META.get('HTTP_USER_AGENT', ''),
                url=request.path,
                method=request.method
            )

            return Response({
                'message': f'Usuario {user.username} convertido en staff exitosamente',
                'data': serializer.data
            })
        except Exception as e:
            return Response({
                'error': 'Error al convertir usuario en staff',
                'details': str(e)
            }, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=['post'], permission_classes=[permissions.IsAdmin])
    def remove_staff(self, request, pk=None):
        """Remover privilegios de staff"""
        try:
            user = self.get_object()
            # Capturar datos anteriores
            old_data = BitacoraManager._serialize_object(user)
            user.is_staff = False
            user.save()
            serializer = self.get_serializer(user)

            # Registrar en bitácora
            BitacoraManager.log_update(
                user=request.user,
                model_name='Usuario',
                obj=user,
                old_data=old_data,
                description=f"Removió privilegios de staff: {user.username}",
                ip_address=self.get_client_ip(),
                user_agent=request.META.get('HTTP_USER_AGENT', ''),
                url=request.path,
                method=request.method
            )

            return Response({
                'message': f'Privilegios de staff removidos de {user.username} exitosamente',
                'data': serializer.data
            })
        except Exception as e:
            return Response({
                'error': 'Error al remover privilegios de staff',
                'details': str(e)
            }, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=['post'], permission_classes=[permissions.IsAdmin])
    def change_password(self, request, pk=None):
        """Cambiar contraseña de un usuario (solo admin)"""
        user = self.get_object()
        new_password = request.data.get('new_password')
        confirm_password = request.data.get('confirm_password')

        if not new_password:
            return Response({
                'error': 'La nueva contraseña es requerida'
            }, status=status.HTTP_400_BAD_REQUEST)

        if new_password != confirm_password:
            return Response({
                'error': 'Las contraseñas no coinciden'
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            user.set_password(new_password)
            user.save()

            # Registrar en bitácora
            BitacoraManager.log_update(
                user=request.user,
                model_name='Usuario',
                obj=user,
                description=f"Cambió contraseña de: {user.username}",
                ip_address=self.get_client_ip(),
                user_agent=request.META.get('HTTP_USER_AGENT', ''),
                url=request.path,
                method=request.method
            )

            return Response({
                'message': f'Contraseña de {user.username} cambiada exitosamente'
            })
        except Exception as e:
            return Response({
                'error': 'Error al cambiar contraseña',
                'details': str(e)
            }, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=['post'], permission_classes=[IsAuthenticated])
    def change_my_password(self, request):
        """Cambiar contraseña del usuario actual"""
        user = request.user
        current_password = request.data.get('current_password')
        new_password = request.data.get('new_password')
        confirm_password = request.data.get('confirm_password')

        if not user.check_password(current_password):
            return Response({
                'error': 'La contraseña actual es incorrecta'
            }, status=status.HTTP_400_BAD_REQUEST)

        if new_password != confirm_password:
            return Response({
                'error': 'Las contraseñas no coinciden'
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            user.set_password(new_password)
            user.save()

            # Registrar en bitácora
            BitacoraManager.log_update(
                user=user,
                model_name='Usuario',
                obj=user,
                description=f"Usuario cambió su propia contraseña: {user.username}",
                ip_address=self.get_client_ip(),
                user_agent=request.META.get('HTTP_USER_AGENT', ''),
                url=request.path,
                method=request.method
            )

            return Response({
                'message': 'Contraseña cambiada exitosamente'
            })
        except Exception as e:
            return Response({
                'error': 'Error al cambiar contraseña',
                'details': str(e)
            }, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=['get'], permission_classes=[permissions.IsAdmin])
    def stats(self, request):
        """Estadísticas detalladas de usuarios"""
        total_users = Usuario.objects.count()
        active_users = Usuario.objects.filter(is_active=True).count()
        inactive_users = Usuario.objects.filter(is_active=False).count()
        staff_users = Usuario.objects.filter(is_staff=True).count()
        superuser_users = Usuario.objects.filter(is_superuser=True).count()

        # Estadísticas por grupos
        groups_stats = {}
        from django.contrib.auth.models import Group
        for group in Group.objects.all():
            groups_stats[group.name] = group.user_set.count()

        # Usuarios recientes (últimos 30 días)
        from django.utils import timezone
        from datetime import timedelta
        thirty_days_ago = timezone.now() - timedelta(days=30)
        recent_users = Usuario.objects.filter(date_joined__gte=thirty_days_ago).count()

        return Response({
            'total_users': total_users,
            'active_users': active_users,
            'inactive_users': inactive_users,
            'staff_users': staff_users,
            'superuser_users': superuser_users,
            'regular_users': total_users - staff_users,
            'groups_stats': groups_stats,
            'recent_users': recent_users,
            'users_created_today': Usuario.objects.filter(
                date_joined__date=timezone.now().date()
            ).count()
        })

    @action(detail=False, methods=['get'], permission_classes=[permissions.IsAdmin])
    def inactive_users(self, request):
        """Listar usuarios inactivos"""
        inactive_users = Usuario.objects.filter(is_active=False)
        page = self.paginate_queryset(inactive_users)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = self.get_serializer(inactive_users, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=['post'], permission_classes=[permissions.IsAdmin])
    def bulk_activate(self, request):
        """Activar múltiples usuarios"""
        user_ids = request.data.get('user_ids', [])
        if not user_ids:
            return Response({
                'error': 'Se requieren IDs de usuarios'
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            users = Usuario.objects.filter(id__in=user_ids)
            count = users.update(is_active=True)

            # Registrar en bitácora
            BitacoraManager.registrar_accion(
                usuario=request.user,
                accion='BULK_UPDATE',
                modelo='Usuario',
                descripcion=f"Activó {count} usuarios en lote",
                ip_address=self.get_client_ip(),
                user_agent=request.META.get('HTTP_USER_AGENT', ''),
                url=request.path,
                metodo_http=request.method
            )

            return Response({
                'message': f'{count} usuarios activados exitosamente'
            })
        except Exception as e:
            return Response({
                'error': 'Error al activar usuarios',
                'details': str(e)
            }, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=['post'], permission_classes=[permissions.IsAdmin])
    def bulk_deactivate(self, request):
        """Desactivar múltiples usuarios"""
        user_ids = request.data.get('user_ids', [])
        if not user_ids:
            return Response({
                'error': 'Se requieren IDs de usuarios'
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            # No permitir desactivar el último superusuario
            superusers = Usuario.objects.filter(id__in=user_ids, is_superuser=True)
            if superusers.exists() and Usuario.objects.filter(is_superuser=True).exclude(id__in=user_ids).count() == 0:
                return Response({
                    'error': 'No se puede desactivar el último superusuario del sistema'
                }, status=status.HTTP_400_BAD_REQUEST)

            users = Usuario.objects.filter(id__in=user_ids)
            count = users.update(is_active=False)

            # Registrar en bitácora
            BitacoraManager.registrar_accion(
                usuario=request.user,
                accion='BULK_UPDATE',
                modelo='Usuario',
                descripcion=f"Desactivó {count} usuarios en lote",
                ip_address=self.get_client_ip(),
                user_agent=request.META.get('HTTP_USER_AGENT', ''),
                url=request.path,
                metodo_http=request.method
            )

            return Response({
                'message': f'{count} usuarios desactivados exitosamente'
            })
        except Exception as e:
            return Response({
                'error': 'Error al desactivar usuarios',
                'details': str(e)
            }, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=['put'], permission_classes=[IsAuthenticated])
    def profile(self, request):
        """Actualizar perfil del usuario actual"""
        user = request.user
        
        # Solo permitir actualizar ciertos campos del perfil
        allowed_fields = ['first_name', 'last_name', 'telefono', 'telefono_fijo', 
                         'numero_carnet', 'ciudad_emision', 'fecha_nacimiento', 'nit', 'metodo_pago_preferido', 'banco_entidad']
        
        # Filtrar solo los campos permitidos
        update_data = {k: v for k, v in request.data.items() if k in allowed_fields}
        
        if not update_data:
            return Response({
                'error': 'No se proporcionaron campos válidos para actualizar'
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            # Capturar datos anteriores para bitácora
            old_data = {field: getattr(user, field, None) for field in allowed_fields}
            
            # Actualizar campos
            for field, value in update_data.items():
                setattr(user, field, value)
            
            user.save()

            # Registrar en bitácora
            BitacoraManager.log_update(
                user=request.user,
                model_name='Usuario',
                obj=user,
                old_data=old_data,
                description=f"Usuario actualizó su perfil",
                ip_address=self.get_client_ip(),
                user_agent=request.META.get('HTTP_USER_AGENT', ''),
                url=request.build_absolute_uri(),
                method=request.method
            )

            # Serializar respuesta
            serializer = serializers.UsuarioProfileSerializer(user)
            return Response({
                'message': 'Perfil actualizado exitosamente',
                'user': serializer.data
            })

        except Exception as e:
            return Response({
                'error': f'Error al actualizar perfil: {str(e)}'
            }, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=['post'], permission_classes=[IsAuthenticated])
    def change_my_password(self, request):
        """Cambiar contraseña del usuario actual"""
        user = request.user
        current_password = request.data.get('current_password')
        new_password = request.data.get('new_password')

        if not current_password or not new_password:
            return Response({
                'error': 'Se requieren current_password y new_password'
            }, status=status.HTTP_400_BAD_REQUEST)

        # Verificar contraseña actual
        if not user.check_password(current_password):
            return Response({
                'error': 'La contraseña actual es incorrecta'
            }, status=status.HTTP_400_BAD_REQUEST)

        # Validar nueva contraseña
        if len(new_password) < 8:
            return Response({
                'error': 'La nueva contraseña debe tener al menos 8 caracteres'
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            # Cambiar contraseña
            user.set_password(new_password)
            user.save()

            # Registrar en bitácora
            BitacoraManager.log_update(
                user=request.user,
                model_name='Usuario',
                obj=user,
                description=f"Usuario cambió su contraseña",
                ip_address=self.get_client_ip(),
                user_agent=request.META.get('HTTP_USER_AGENT', ''),
                url=request.build_absolute_uri(),
                method=request.method
            )

            return Response({
                'message': 'Contraseña cambiada exitosamente'
            })

        except Exception as e:
            return Response({
                'error': f'Error al cambiar contraseña: {str(e)}'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    def get_client_ip(self):
        """Obtener la IP del cliente desde la request"""
        x_forwarded_for = self.request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = self.request.META.get('REMOTE_ADDR')
        return ip



class CustomTokenObtainPairView(TokenObtainPairView):
    serializer_class = CustomTokenObtainPairSerializer


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def logout(request):
    """Logout from current device by blacklisting the provided refresh token."""
    refresh_token = request.data.get('refresh')
    if not refresh_token:
        return Response({'error': 'refresh token is required'}, status=status.HTTP_400_BAD_REQUEST)

    # Parse refresh token
    try:
        token = RefreshToken(refresh_token)
    except Exception as e:
        # Could not parse the refresh token
        BitacoraManager.log_update(
            user=request.user,
            model_name='Auth',
            obj=request.user,
            description='Logout failed - invalid refresh token',
            ip_address=request.META.get('REMOTE_ADDR'),
            user_agent=request.META.get('HTTP_USER_AGENT', ''),
            url=request.path,
            method=request.method
        )
        return Response({'error': 'Invalid refresh token', 'details': str(e)}, status=status.HTTP_400_BAD_REQUEST)

    # Blacklist the token
    try:
        token.blacklist()
    except Exception as e:
        BitacoraManager.log_update(
            user=request.user,
            model_name='Auth',
            obj=request.user,
            description='Logout failed - could not blacklist token',
            ip_address=request.META.get('REMOTE_ADDR'),
            user_agent=request.META.get('HTTP_USER_AGENT', ''),
            url=request.path,
            method=request.method
        )
        return Response({'error': 'Could not blacklist token', 'details': str(e)}, status=status.HTTP_400_BAD_REQUEST)

    BitacoraManager.log_update(
        user=request.user,
        model_name='Auth',
        obj=request.user,
        description='Logout from device (blacklisted refresh token)',
        ip_address=request.META.get('REMOTE_ADDR'),
        user_agent=request.META.get('HTTP_USER_AGENT', ''),
        url=request.path,
        method=request.method
    )

    return Response({'message': 'Logged out from device'}, status=status.HTTP_200_OK)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def logout_all(request):
    """Logout from all devices by blacklisting all outstanding refresh tokens for the user."""
    try:
        from rest_framework_simplejwt.token_blacklist.models import OutstandingToken, BlacklistedToken

        tokens = OutstandingToken.objects.filter(user_id=request.user.id)
        count = 0
        for t in tokens:
            try:
                BlacklistedToken.objects.get_or_create(token=t)
                count += 1
            except Exception as e:
                # Log individual failures but continue
                BitacoraManager.log_update(
                    user=request.user,
                    model_name='Auth',
                    obj_str=str(request.user),
                    description='Logout all - failed to blacklist one token',
                    ip_address=request.META.get('REMOTE_ADDR'),
                    user_agent=request.META.get('HTTP_USER_AGENT', ''),
                    url=request.path,
                    method=request.method
                )
                continue

        BitacoraManager.log_update(
            user=request.user,
            model_name='Auth',
            obj_str=str(request.user),
            description=f'Logout from all devices (blacklisted {count} tokens)',
            ip_address=request.META.get('REMOTE_ADDR'),
            user_agent=request.META.get('HTTP_USER_AGENT', ''),
            url=request.path,
            method=request.method
        )

        return Response({'message': f'Logged out from all devices ({count} tokens blacklisted)'}, status=status.HTTP_200_OK)
    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)


class BitacoraViewSet(viewsets.ReadOnlyModelViewSet):
    """ViewSet para consultar la bitácora de auditoría - SOLO ADMINISTRADORES"""
    queryset = models.Bitacora.objects.select_related('usuario').all()
    serializer_class = serializers.BitacoraSerializer
    permission_classes = [permissions.IsAdmin]  # Solo administradores pueden acceder
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['usuario', 'accion', 'modelo', 'exito', 'ip_address']
    search_fields = ['descripcion', 'usuario__username', 'usuario__email', 'modelo', 'objeto_id']
    ordering_fields = ['created_at', 'usuario', 'accion', 'modelo']
    ordering = ['-created_at']

    def get_queryset(self):
        """SOLO administradores pueden ver la bitácora completa"""
        queryset = super().get_queryset()
        user = self.request.user

        # Solo administradores pueden acceder a la bitácora
        if user.is_staff or user.is_superuser or user.groups.filter(name='ADMIN').exists():
            return queryset

        # Si no es admin, no mostrar nada (aunque el permiso ya debería bloquear el acceso)
        return queryset.none()

    @action(detail=False, methods=['get'], permission_classes=[permissions.IsAdmin])
    def stats(self, request):
        """Estadísticas detalladas de la bitácora"""
        from django.utils import timezone
        from django.db.models import Count, Avg
        from datetime import timedelta

        now = timezone.now()
        today = now.date()
        week_ago = now - timedelta(days=7)
        month_ago = now - timedelta(days=30)

        # Estadísticas básicas
        total_registros = self.get_queryset().count()
        registros_hoy = self.get_queryset().filter(created_at__date=today).count()
        registros_semana = self.get_queryset().filter(created_at__gte=week_ago).count()
        registros_mes = self.get_queryset().filter(created_at__gte=month_ago).count()

        # Acciones más comunes
        acciones_comunes = self.get_queryset().values('accion').annotate(
            count=Count('id')
        ).order_by('-count')[:10]

        acciones_mas_comunes = {item['accion']: item['count'] for item in acciones_comunes}

        # Usuarios más activos
        usuarios_activos = self.get_queryset().values('usuario__username').annotate(
            count=Count('id')
        ).order_by('-count')[:10]

        usuarios_mas_activos = [
            {'usuario': item['usuario__username'], 'acciones': item['count']}
            for item in usuarios_activos
        ]

        # Modelos más afectados
        modelos_afectados = self.get_queryset().exclude(modelo='').values('modelo').annotate(
            count=Count('id')
        ).order_by('-count')[:10]

        modelos_mas_afectados = {item['modelo']: item['count'] for item in modelos_afectados}

        # Tasa de éxito
        total_con_exito = self.get_queryset().filter(exito=True).count()
        tasa_exito = (total_con_exito / total_registros * 100) if total_registros > 0 else 0

        # Tiempo promedio de respuesta
        tiempo_promedio = self.get_queryset().exclude(duracion_ms__isnull=True).aggregate(
            avg_time=Avg('duracion_ms')
        )['avg_time'] or 0

        return Response({
            'total_registros': total_registros,
            'registros_hoy': registros_hoy,
            'registros_semana': registros_semana,
            'registros_mes': registros_mes,
            'acciones_mas_comunes': acciones_mas_comunes,
            'usuarios_mas_activos': usuarios_mas_activos,
            'modelos_mas_afectados': modelos_mas_afectados,
            'tasa_exito': round(tasa_exito, 2),
            'tiempo_promedio_respuesta': round(tiempo_promedio, 2)
        })

    @action(detail=False, methods=['get'], permission_classes=[permissions.IsAdmin])
    def acciones_por_fecha(self, request):
        """Acciones agrupadas por fecha"""
        from django.db.models.functions import TruncDate

        acciones_fecha = self.get_queryset().annotate(
            fecha=TruncDate('created_at')
        ).values('fecha').annotate(
            count=Count('id')
        ).order_by('-fecha')[:30]  # Últimos 30 días

        return Response(list(acciones_fecha))

    @action(detail=False, methods=['get'], permission_classes=[permissions.IsAdmin])
    def errores(self, request):
        """Mostrar solo registros de error"""
        errores = self.get_queryset().filter(exito=False)
        page = self.paginate_queryset(errores)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = self.get_serializer(errores, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=['get'], permission_classes=[permissions.IsAdmin])
    def mis_acciones(self, request):
        """Acciones realizadas por el usuario actual - SOLO PARA ADMIN"""
        mis_acciones = self.get_queryset().filter(usuario=request.user)
        page = self.paginate_queryset(mis_acciones)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = self.get_serializer(mis_acciones, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=['post'], permission_classes=[permissions.IsAdmin])
    def limpiar_antiguos(self, request):
        """Eliminar registros antiguos de bitácora"""
        dias = request.data.get('dias', 90)  # Por defecto 90 días

        if not isinstance(dias, int) or dias < 1:
            return Response({
                'error': 'El número de días debe ser un entero positivo'
            }, status=status.HTTP_400_BAD_REQUEST)

        from django.utils import timezone
        from datetime import timedelta

        fecha_limite = timezone.now() - timedelta(days=dias)
        registros_eliminados, _ = self.get_queryset().filter(created_at__lt=fecha_limite).delete()

        return Response({
            'message': f'Se eliminaron {registros_eliminados} registros antiguos de bitácora'
        })

    @action(detail=False, methods=['get'], permission_classes=[permissions.IsAdmin])
    def export(self, request):
        """Exportar bitácora a CSV (básico)"""
        import csv
        from django.http import HttpResponse

        queryset = self.get_queryset()

        # Aplicar filtros si existen
        usuario = request.query_params.get('usuario')
        accion = request.query_params.get('accion')
        fecha_desde = request.query_params.get('fecha_desde')
        fecha_hasta = request.query_params.get('fecha_hasta')

        if usuario:
            queryset = queryset.filter(usuario__username__icontains=usuario)
        if accion:
            queryset = queryset.filter(accion=accion)
        if fecha_desde:
            queryset = queryset.filter(created_at__date__gte=fecha_desde)
        if fecha_hasta:
            queryset = queryset.filter(created_at__date__lte=fecha_hasta)

        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="bitacora.csv"'

        writer = csv.writer(response)
        writer.writerow([
            'Fecha', 'Usuario', 'Acción', 'Modelo', 'Objeto ID',
            'Descripción', 'IP', 'Éxito'
        ])

        for registro in queryset[:1000]:  # Limitar a 1000 registros para evitar timeouts
            writer.writerow([
                registro.created_at.strftime('%Y-%m-%d %H:%M:%S'),
                registro.usuario.username if registro.usuario else 'Sistema',
                registro.get_accion_display(),
                registro.modelo,
                registro.objeto_id,
                registro.descripcion[:100],  # Limitar descripción
                registro.ip_address or '',
                'Sí' if registro.exito else 'No'
            ])

        return response
    


class ResidenciaViewSet(viewsets.ModelViewSet):
    """ViewSet para gestión de residencias"""
    queryset = models.Residencia.objects.prefetch_related('residentes').all()
    serializer_class = serializers.ResidenciaSerializer
    permission_classes = [permissions.IsAdmin | permissions.IsResidenteOrInquilino]
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['estado']
    search_fields = ['nombre', 'direccion', 'numero_unidad']
    ordering_fields = ['numero_unidad', 'nombre', 'created_at']
    ordering = ['numero_unidad']

    def get_queryset(self):
        """Filtrar residencias según permisos del usuario"""
        queryset = super().get_queryset()
        user = self.request.user

        # Si no es admin, mostrar solo residencias relacionadas con el usuario
        if not (user.is_staff or user.is_superuser or
                user.groups.filter(name__in=['ADMIN']).exists()):
            try:
                residente = user.residente
                queryset = queryset.filter(residentes__usuario=user)
            except:
                # Si no tiene residente asociado, no mostrar nada
                queryset = queryset.none()

        return queryset.distinct()

    @action(detail=True, methods=['get'], permission_classes=[permissions.IsResidenteOrInquilino])
    def residentes(self, request, pk=None):
        """Obtener residentes de una residencia"""
        residencia = self.get_object()
        residentes = residencia.residentes.filter(estado=True)
        serializer = serializers.ResidenteSerializer(residentes, many=True, context={'request': request})
        return Response(serializer.data)

    @action(detail=True, methods=['get'], permission_classes=[permissions.IsResidenteOrInquilino])
    def mascotas(self, request, pk=None):
        """Obtener mascotas de una residencia"""
        residencia = self.get_object()
        mascotas = residencia.mascotas.all()
        serializer = serializers.MascotaSerializer(mascotas, many=True, context={'request': request})
        return Response(serializer.data)

    def perform_create(self, serializer):
        """Crear residencia con registro en bitácora"""
        residencia = serializer.save()
        BitacoraManager.log_create(
            user=self.request.user,
            model_name='Residencia',
            obj=residencia,
            description=f"Creó residencia: {residencia.nombre}",
            ip_address=self.get_client_ip(),
            user_agent=self.request.META.get('HTTP_USER_AGENT', ''),
            url=self.request.path,
            method=self.request.method
        )

    def perform_update(self, serializer):
        """Actualizar residencia con registro en bitácora"""
        old_data = BitacoraManager._serialize_object(serializer.instance)
        residencia = serializer.save()
        BitacoraManager.log_update(
            user=self.request.user,
            model_name='Residencia',
            obj=residencia,
            old_data=old_data,
            description=f"Actualizó residencia: {residencia.nombre}",
            ip_address=self.get_client_ip(),
            user_agent=self.request.META.get('HTTP_USER_AGENT', ''),
            url=self.request.path,
            method=self.request.method
        )

    def perform_destroy(self, instance):
        """Eliminar residencia con registro en bitácora"""
        BitacoraManager.log_delete(
            user=self.request.user,
            model_name='Residencia',
            obj_id=str(instance.pk),
            obj_str=str(instance),
            description=f"Eliminó residencia: {instance.nombre}",
            ip_address=self.get_client_ip(),
            user_agent=self.request.META.get('HTTP_USER_AGENT', ''),
            url=self.request.path,
            method=self.request.method
        )
        instance.delete()

    def get_client_ip(self):
        """Obtener la IP del cliente desde la request"""
        x_forwarded_for = self.request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = self.request.META.get('REMOTE_ADDR')
        return ip


class ResidenteViewSet(viewsets.ModelViewSet):
    """ViewSet para gestión de residentes"""
    queryset = models.Residente.objects.select_related('usuario', 'residencia').all()
    permission_classes = [permissions.IsAdmin | permissions.IsResidenteOrInquilino]
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['residencia', 'tipo', 'estado', 'sexo']
    search_fields = ['nombre', 'apellido', 'cedula', 'email', 'telefono']
    ordering_fields = ['apellido', 'nombre', 'fecha_ingreso', 'created_at']
    ordering = ['apellido', 'nombre']

    def get_serializer_class(self):
        if self.action == 'create':
            return serializers.ResidenteCreateSerializer
        return serializers.ResidenteSerializer

    def get_queryset(self):
        """Filtrar residentes según permisos del usuario"""
        queryset = super().get_queryset()
        user = self.request.user

        # Si no es admin, mostrar solo residentes relacionados con el usuario
        if not (user.is_staff or user.is_superuser or
                user.groups.filter(name__in=['ADMIN']).exists()):
            try:
                residente = user.residente
                # Mostrar residente propio y otros residentes de la misma residencia
                queryset = queryset.filter(residencia=residente.residencia)
            except:
                # Si no tiene residente asociado, no mostrar nada
                queryset = queryset.none()

        return queryset

    @action(detail=False, methods=['get'], permission_classes=[permissions.IsResidenteOrInquilino])
    def mis_datos(self, request):
        """Obtener datos del residente actual"""
        try:
            residente = request.user.residente
            serializer = self.get_serializer(residente)
            return Response(serializer.data)
        except:
            return Response(
                {'error': 'No se encontró información de residente para este usuario'},
                status=status.HTTP_404_NOT_FOUND
            )

    @action(detail=True, methods=['get'], permission_classes=[permissions.IsResidenteOrInquilino])
    def mascotas(self, request, pk=None):
        """Obtener mascotas de un residente"""
        residente = self.get_object()
        mascotas = residente.mascotas.all()
        serializer = serializers.MascotaSerializer(mascotas, many=True, context={'request': request})
        return Response(serializer.data)

    def perform_create(self, serializer):
        """Crear residente con registro en bitácora"""
        residente = serializer.save()
        BitacoraManager.log_create(
            user=self.request.user,
            model_name='Residente',
            obj=residente,
            description=f"Creó residente: {residente.nombre} {residente.apellido}",
            ip_address=self.get_client_ip(),
            user_agent=self.request.META.get('HTTP_USER_AGENT', ''),
            url=self.request.path,
            method=self.request.method
        )

    def perform_update(self, serializer):
        """Actualizar residente con registro en bitácora"""
        old_data = BitacoraManager._serialize_object(serializer.instance)
        residente = serializer.save()
        BitacoraManager.log_update(
            user=self.request.user,
            model_name='Residente',
            obj=residente,
            old_data=old_data,
            description=f"Actualizó residente: {residente.nombre} {residente.apellido}",
            ip_address=self.get_client_ip(),
            user_agent=self.request.META.get('HTTP_USER_AGENT', ''),
            url=self.request.path,
            method=self.request.method
        )

    def perform_destroy(self, instance):
        """Eliminar residente con registro en bitácora"""
        BitacoraManager.log_delete(
            user=self.request.user,
            model_name='Residente',
            obj_id=str(instance.pk),
            obj_str=str(instance),
            description=f"Eliminó residente: {instance.nombre} {instance.apellido}",
            ip_address=self.get_client_ip(),
            user_agent=self.request.META.get('HTTP_USER_AGENT', ''),
            url=self.request.path,
            method=self.request.method
        )
        instance.delete()

    def get_client_ip(self):
        """Obtener la IP del cliente desde la request"""
        x_forwarded_for = self.request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = self.request.META.get('REMOTE_ADDR')
        return ip


class MascotaViewSet(viewsets.ModelViewSet):
    """ViewSet para gestión de mascotas"""
    queryset = models.Mascota.objects.select_related('residencia', 'residente').all()
    serializer_class = serializers.MascotaSerializer
    permission_classes = [permissions.IsAdmin | permissions.IsResidenteOrInquilino]
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['residencia', 'residente', 'especie', 'vacunas_al_dia']
    search_fields = ['nombre', 'especie', 'raza']
    ordering_fields = ['nombre', 'especie', 'edad', 'created_at']
    ordering = ['nombre']

    def get_queryset(self):
        """Filtrar mascotas según permisos del usuario"""
        queryset = super().get_queryset()
        user = self.request.user

        # Si no es admin, mostrar solo mascotas relacionadas con el usuario
        if not (user.is_staff or user.is_superuser or
                user.groups.filter(name__in=['ADMIN']).exists()):
            try:
                residente = user.residente
                # Mostrar mascotas de la residencia del usuario
                queryset = queryset.filter(residencia=residente.residencia)
            except:
                # Si no tiene residente asociado, no mostrar nada
                queryset = queryset.none()

        return queryset

    @action(detail=False, methods=['get'], permission_classes=[permissions.IsResidenteOrInquilino])
    def mis_mascotas(self, request):
        """Obtener mascotas del residente actual"""
        try:
            residente = request.user.residente
            mascotas = self.get_queryset().filter(residente=residente)
            serializer = self.get_serializer(mascotas, many=True)
            return Response(serializer.data)
        except:
            return Response(
                {'error': 'No se encontró información de residente para este usuario'},
                status=status.HTTP_404_NOT_FOUND
            )

    @action(detail=True, methods=['post'], permission_classes=[permissions.IsAdmin | permissions.IsResidente])
    def marcar_vacunas(self, request, pk=None):
        """Marcar vacunas al día"""
        mascota = self.get_object()
        old_data = BitacoraManager._serialize_object(mascota)
        mascota.vacunas_al_dia = True
        mascota.save()

        # Registrar en bitácora
        BitacoraManager.log_update(
            user=request.user,
            model_name='Mascota',
            obj=mascota,
            old_data=old_data,
            description=f"Marcó vacunas al día: {mascota.nombre}",
            ip_address=self.get_client_ip(),
            user_agent=request.META.get('HTTP_USER_AGENT', ''),
            url=request.path,
            method=request.method
        )

        serializer = self.get_serializer(mascota)
        return Response(serializer.data)

    def perform_create(self, serializer):
        """Crear mascota con registro en bitácora"""
        mascota = serializer.save()
        BitacoraManager.log_create(
            user=self.request.user,
            model_name='Mascota',
            obj=mascota,
            description=f"Creó mascota: {mascota.nombre}",
            ip_address=self.get_client_ip(),
            user_agent=self.request.META.get('HTTP_USER_AGENT', ''),
            url=self.request.path,
            method=self.request.method
        )

    def perform_update(self, serializer):
        """Actualizar mascota con registro en bitácora"""
        old_data = BitacoraManager._serialize_object(serializer.instance)
        mascota = serializer.save()
        BitacoraManager.log_update(
            user=self.request.user,
            model_name='Mascota',
            obj=mascota,
            old_data=old_data,
            description=f"Actualizó mascota: {mascota.nombre}",
            ip_address=self.get_client_ip(),
            user_agent=self.request.META.get('HTTP_USER_AGENT', ''),
            url=self.request.path,
            method=self.request.method
        )

    def perform_destroy(self, instance):
        """Eliminar mascota con registro en bitácora"""
        BitacoraManager.log_delete(
            user=self.request.user,
            model_name='Mascota',
            obj_id=str(instance.pk),
            obj_str=str(instance),
            description=f"Eliminó mascota: {instance.nombre}",
            ip_address=self.get_client_ip(),
            user_agent=self.request.META.get('HTTP_USER_AGENT', ''),
            url=self.request.path,
            method=self.request.method
        )
        instance.delete()

    def get_client_ip(self):
        """Obtener la IP del cliente desde la request"""
        x_forwarded_for = self.request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = self.request.META.get('REMOTE_ADDR')
        return ip


@api_view(['POST'])
@permission_classes([AllowAny])
def password_reset_request(request):
    """Solicitar reset de contraseña"""
    serializer = serializers.PasswordResetRequestSerializer(data=request.data)
    if serializer.is_valid():
        email = serializer.validated_data['email']
        user = Usuario.objects.get(email=email)

        # Invalidar tokens anteriores del usuario
        models.PasswordResetToken.objects.filter(
            user=user,
            used=False
        ).update(used=True)

        # Crear nuevo token
        token = get_random_string(64)
        expires_at = timezone.now() + timedelta(hours=24)  # Token válido por 24 horas

        reset_token = models.PasswordResetToken.objects.create(
            user=user,
            token=token,
            expires_at=expires_at
        )

        # Enviar email
        try:
            subject = 'Recuperación de contraseña - Sistema de Condominios'
            context = {
                'user': user,
                'token': token,
                'reset_url': f"{settings.FRONTEND_URL}/reset-password/{token}" if hasattr(settings, 'FRONTEND_URL') else f"/reset-password/{token}",
                'expires_hours': 24
            }

            html_message = render_to_string('accounts/password_reset_email.html', context)
            plain_message = render_to_string('accounts/password_reset_email.txt', context)

            send_mail(
                subject=subject,
                message=plain_message,
                html_message=html_message,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[email],
                fail_silently=False,
            )

            # Registrar en bitácora
            BitacoraManager.log_update(
                user=user,
                model_name='Usuario',
                obj=user,
                old_data={},
                description=f"Solicitó recuperación de contraseña",
                ip_address=get_client_ip_from_request(request),
                user_agent=request.META.get('HTTP_USER_AGENT', ''),
                url=request.path,
                method=request.method
            )

        except Exception as e:
            # Log del error pero no fallar la request
            print(f"Error enviando email: {e}")

        return Response({
            'message': 'Se ha enviado un enlace de recuperación a tu correo electrónico.'
        }, status=status.HTTP_200_OK)

    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['POST'])
@permission_classes([AllowAny])
def password_reset_confirm(request):
    """Confirmar reset de contraseña"""
    serializer = serializers.PasswordResetConfirmSerializer(data=request.data)
    if serializer.is_valid():
        token = serializer.validated_data['token']
        password = serializer.validated_data['password']

        # Obtener y validar token
        reset_token = models.PasswordResetToken.objects.get(token=token, used=False)

        if reset_token.is_expired():
            return Response({
                'error': 'El token ha expirado.'
            }, status=status.HTTP_400_BAD_REQUEST)

        # Cambiar contraseña
        user = reset_token.user
        user.set_password(password)
        user.save()

        # Marcar token como usado
        reset_token.used = True
        reset_token.save()

        # Registrar en bitácora
        BitacoraManager.log_update(
            user=user,
            model_name='Usuario',
            obj=user,
            old_data={},
            description=f"Cambió contraseña mediante recuperación",
            ip_address=get_client_ip_from_request(request),
            user_agent=request.META.get('HTTP_USER_AGENT', ''),
            url=request.path,
            method=request.method
        )

        return Response({
            'message': 'Contraseña cambiada exitosamente.'
        }, status=status.HTTP_200_OK)

    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


def get_client_ip_from_request(request):
    """Función helper para obtener IP del cliente"""
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        ip = x_forwarded_for.split(',')[0]
    else:
        ip = request.META.get('REMOTE_ADDR')
    return ip


class VehiculoViewSet(viewsets.ModelViewSet):
    """ViewSet para gestión de vehículos"""
    queryset = models.Vehiculo.objects.select_related('residente__residencia', 'residente__usuario')
    serializer_class = serializers.VehiculoSerializer
    permission_classes = [permissions.IsAdmin]
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['residente', 'estado', 'residente__residencia']
    search_fields = ['placa', 'marca', 'modelo', 'residente__nombre', 'residente__apellido']
    ordering_fields = ['placa', 'marca', 'anio', 'created_at']
    ordering = ['placa']

    def perform_create(self, serializer):
        """Crear vehículo con registro en bitácora"""
        vehiculo = serializer.save()
        BitacoraManager.log_create(
            user=self.request.user,
            model_name='Vehiculo',
            obj=vehiculo,
            description=f"Registró vehículo: {vehiculo.placa}",
            ip_address=self.get_client_ip(),
            user_agent=self.request.META.get('HTTP_USER_AGENT', ''),
            url=self.request.path,
            method=self.request.method
        )

    def perform_update(self, serializer):
        """Actualizar vehículo con registro en bitácora"""
        old_data = BitacoraManager._serialize_object(serializer.instance)
        vehiculo = serializer.save()
        BitacoraManager.log_update(
            user=self.request.user,
            model_name='Vehiculo',
            obj=vehiculo,
            old_data=old_data,
            description=f"Actualizó vehículo: {vehiculo.placa}",
            ip_address=self.get_client_ip(),
            user_agent=self.request.META.get('HTTP_USER_AGENT', ''),
            url=self.request.path,
            method=self.request.method
        )

    def perform_destroy(self, instance):
        """Eliminar vehículo con registro en bitácora"""
        BitacoraManager.log_delete(
            user=self.request.user,
            model_name='Vehiculo',
            obj_id=str(instance.pk),
            obj_str=str(instance),
            description=f"Eliminó vehículo: {instance.placa}",
            ip_address=self.get_client_ip(),
            user_agent=self.request.META.get('HTTP_USER_AGENT', ''),
            url=self.request.path,
            method=self.request.method
        )
        instance.delete()

    def get_client_ip(self):
        """Obtener la IP del cliente desde la request"""
        x_forwarded_for = self.request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = self.request.META.get('REMOTE_ADDR')
        return ip


class PermisoViewSet(viewsets.ReadOnlyModelViewSet):
    """ViewSet de solo lectura para permisos del sistema"""
    queryset = Permission.objects.all().select_related('content_type').order_by('content_type__app_label', 'content_type__model', 'codename')
    permission_classes = [permissions.IsAdmin]
    
    def list(self, request, *args, **kwargs):
        """Listar todos los permisos disponibles en el sistema"""
        permisos = self.get_queryset()
        data = []
        for permiso in permisos:
            data.append({
                'id': permiso.id,
                'name': permiso.name,
                'codename': permiso.codename,
                'content_type': permiso.content_type.model,
                'app_label': permiso.content_type.app_label,
                'model': permiso.content_type.model,
                'content_type_id': permiso.content_type_id
            })
        return Response(data)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def residentes_completos(request):
    """
    Endpoint que devuelve todos los residentes tanto de la tabla Residente 
    como usuarios con rol de residente (sin importar mayúsculas/minúsculas)
    """
    try:
        from django.contrib.auth.models import Group
        from django.db.models import Q
        
        residentes_data = []
        
        # 1. Obtener residentes registrados en la tabla Residente
        residentes_tabla = models.Residente.objects.filter(estado=True).select_related(
            'usuario', 'residencia'
        )
        
        for residente in residentes_tabla:
            residentes_data.append({
                'id': residente.id,
                'nombre': residente.nombre_completo.split()[0] if residente.nombre_completo else '',
                'apellido': ' '.join(residente.nombre_completo.split()[1:]) if len(residente.nombre_completo.split()) > 1 else '',
                'cedula': residente.cedula_principal or '',
                'email': residente.email_principal or '',
                'telefono': residente.telefono_principal or '',
                'residencia_info': {
                    'nombre': residente.residencia.nombre if residente.residencia else 'Sin residencia',
                    'numero_unidad': residente.residencia.numero_unidad if residente.residencia else 'N/A'
                },
                'tipo': residente.tipo,
                'origen': 'tabla_residente'
            })
        
        # 2. Obtener usuarios con rol de residente (case-insensitive)
        grupos_residente = Group.objects.filter(name__iexact='residente')
        usuarios_residente = Usuario.objects.filter(
            groups__in=grupos_residente,
            is_active=True
        ).exclude(
            # Excluir usuarios que ya están en la tabla residente
            id__in=residentes_tabla.filter(usuario__isnull=False).values_list('usuario_id', flat=True)
        )
        
        for usuario in usuarios_residente:
            residentes_data.append({
                'id': f"user_{usuario.id}",  # Prefijo para distinguir de IDs de tabla residente
                'nombre': usuario.first_name or 'Sin nombre',
                'apellido': usuario.last_name or 'Sin apellido',
                'cedula': usuario.numero_carnet or '',
                'email': usuario.email or '',
                'telefono': usuario.telefono or '',
                'residencia_info': {
                    'nombre': 'Usuario sin residencia asignada',
                    'numero_unidad': 'N/A'
                },
                'tipo': 'residente_usuario',
                'origen': 'usuario_rol'
            })
        
        # Ordenar por apellido, nombre
        residentes_data.sort(key=lambda x: (x['apellido'], x['nombre']))
        
        return Response({
            'count': len(residentes_data),
            'results': residentes_data
        })
        
    except Exception as e:
        return Response({
            'error': f'Error obteniendo residentes: {str(e)}'
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
