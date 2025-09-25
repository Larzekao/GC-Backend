from django.utils.deprecation import MiddlewareMixin
from django.utils import timezone
from .models import Bitacora


class BitacoraMiddleware(MiddlewareMixin):
    """
    Middleware para registrar automáticamente acciones en la bitácora
    """

    def __init__(self, get_response):
        self.get_response = get_response
        # Rutas que no queremos registrar
        self.exclude_paths = [
            '/admin/jsi18n/',
            '/admin/css/',
            '/admin/js/',
            '/static/',
            '/media/',
            '/favicon.ico',
            '/api/schema/',
            '/docs/',
            '/redoc/',
        ]

        # Métodos que queremos registrar
        self.track_methods = ['GET', 'POST', 'PUT', 'PATCH', 'DELETE']

    def __call__(self, request):
        # Solo procesar si el usuario está autenticado y es un método que queremos trackear
        if (hasattr(request, 'user') and
            request.user.is_authenticated and
            request.method in self.track_methods and
            not self._should_exclude_path(request.path)):

            # Registrar tiempo de inicio
            start_time = timezone.now()

            # Guardar datos antes de la request para comparar después
            old_data = self._capture_request_data(request)

            # Procesar la request
            response = self.get_response(request)

            # Calcular duración
            end_time = timezone.now()
            duration = (end_time - start_time).total_seconds() * 1000  # en ms

            # Registrar en bitácora
            self._log_action(request, response, old_data, duration)

            return response
        else:
            return self.get_response(request)

    def _should_exclude_path(self, path):
        """Verificar si la ruta debe ser excluida del registro"""
        for exclude_path in self.exclude_paths:
            if path.startswith(exclude_path):
                return True
        return False

    def _capture_request_data(self, request):
        """Capturar datos relevantes de la request"""
        data = {
            'method': request.method,
            'path': request.path,
            'user_agent': request.META.get('HTTP_USER_AGENT', ''),
            'ip_address': self._get_client_ip(request),
            'session_id': request.session.session_key if hasattr(request, 'session') else None,
        }

        # Capturar datos del POST/PUT/PATCH si existen
        if request.method in ['POST', 'PUT', 'PATCH']:
            if hasattr(request, 'data') and request.data:
                # Para DRF, los datos ya están parseados
                data['request_data'] = dict(request.data)
            elif hasattr(request, 'POST') and request.POST:
                data['request_data'] = dict(request.POST)

        return data

    def _get_client_ip(self, request):
        """Obtener la IP real del cliente"""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip

    def _log_action(self, request, response, old_data, duration):
        """Registrar la acción en la bitácora"""
        try:
            # Determinar el tipo de acción basado en el método y URL
            accion = self._determine_action_type(request, response)

            # Extraer información del modelo y objeto si es posible
            modelo, objeto_id = self._extract_model_info(request)

            # Crear descripción
            descripcion = self._create_description(request, response, accion)

            # Registrar en bitácora
            Bitacora.registrar_accion(
                usuario=request.user,
                accion=accion,
                modelo=modelo,
                objeto_id=objeto_id,
                descripcion=descripcion,
                ip_address=old_data.get('ip_address'),
                user_agent=old_data.get('user_agent', '')[:500],  # Limitar longitud
                url=request.build_absolute_uri()[:200],  # Limitar longitud
                metodo_http=request.method,
                exito=response.status_code < 400,
                duracion_ms=int(duration),
                session_id=old_data.get('session_id', '')
            )

        except Exception as e:
            # Si hay error al registrar, no queremos que afecte la respuesta
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"Error en BitacoraMiddleware: {e}")

    def _determine_action_type(self, request, response):
        """Determinar el tipo de acción basado en la request"""
        path_parts = request.path.strip('/').split('/')

        # API actions
        if 'api' in path_parts:
            if request.method == 'GET':
                # Si tiene ID, es vista de detalle, sino lista
                if len([p for p in path_parts if p and not p.startswith('api') and p.isdigit()]) > 0:
                    return 'VIEW'
                else:
                    return 'VIEW'  # O 'LIST' si queremos diferenciar
            elif request.method == 'POST':
                return 'CREATE'
            elif request.method in ['PUT', 'PATCH']:
                return 'UPDATE'
            elif request.method == 'DELETE':
                return 'DELETE'

        # Admin actions
        elif 'admin' in path_parts:
            if 'delete' in path_parts or request.method == 'DELETE':
                return 'DELETE'
            elif request.method == 'POST':
                return 'CREATE'
            else:
                return 'VIEW'

        # Auth actions
        elif 'login' in request.path:
            return 'LOGIN'
        elif 'logout' in request.path:
            return 'LOGOUT'

        # Default
        return 'API_ACCESS'

    def _extract_model_info(self, request):
        """Extraer información del modelo y objeto de la URL"""
        path_parts = request.path.strip('/').split('/')

        # Buscar patrones como /api/accounts/usuarios/123/
        try:
            if 'api' in path_parts and 'accounts' in path_parts:
                accounts_index = path_parts.index('accounts')
                if accounts_index + 2 < len(path_parts):
                    model_name = path_parts[accounts_index + 1]
                    object_id = path_parts[accounts_index + 2]

                    # Mapear nombres de URL a nombres de modelo
                    model_mapping = {
                        'usuarios': 'Usuario',
                        'roles': 'Rol',
                        'residencias': 'Residencia',
                        'residentes': 'Residente',
                        'mascotas': 'Mascota',
                        'bitacora': 'Bitacora',
                    }

                    model_name = model_mapping.get(model_name, model_name.title())

                    # Verificar si object_id es numérico
                    if object_id.isdigit():
                        return model_name, object_id

        except (ValueError, IndexError):
            pass

        return '', ''

    def _create_description(self, request, response, accion):
        """Crear descripción de la acción"""
        descriptions = {
            'CREATE': f"Creó un nuevo registro",
            'UPDATE': f"Actualizó un registro",
            'DELETE': f"Eliminó un registro",
            'VIEW': f"Visualizó información",
            'LOGIN': f"Inició sesión en el sistema",
            'LOGOUT': f"Cerró sesión en el sistema",
            'API_ACCESS': f"Accedió a la API",
        }

        base_desc = descriptions.get(accion, f"Realizó acción: {accion}")

        # Añadir código de respuesta
        status_desc = f" (HTTP {response.status_code})"

        return base_desc + status_desc