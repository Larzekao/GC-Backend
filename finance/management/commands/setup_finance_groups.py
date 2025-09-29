from django.core.management.base import BaseCommand
from django.contrib.auth.models import Group


class Command(BaseCommand):
    help = 'Crear grupos básicos para el sistema financiero'

    def handle(self, *args, **options):
        # Grupos necesarios para el sistema
        groups_to_create = [
            'Tesoreria',
            'Administrador',
            'Residente',
        ]

        for group_name in groups_to_create:
            group, created = Group.objects.get_or_create(name=group_name)
            if created:
                self.stdout.write(
                    self.style.SUCCESS(f'Grupo "{group_name}" creado exitosamente')
                )
            else:
                self.stdout.write(
                    self.style.WARNING(f'Grupo "{group_name}" ya existe')
                )

        self.stdout.write(
            self.style.SUCCESS('\n✅ Configuración de grupos completada.\n')
        )
        
        self.stdout.write('📋 Grupos disponibles:')
        self.stdout.write('  • Tesoreria: Puede confirmar pagos y gestionar finanzas')
        self.stdout.write('  • Administrador: Puede confirmar pagos y administrar el sistema')
        self.stdout.write('  • Residente: Usuario estándar del condominio')
        self.stdout.write('')
        self.stdout.write('ℹ️  Los superusuarios y staff también pueden confirmar pagos automáticamente.')