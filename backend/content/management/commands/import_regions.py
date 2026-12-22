from django.core.management.base import BaseCommand
from content.models import Region

class Command(BaseCommand):
    
    help = "Import South African geographical regions"
    
    def handle(self, *args, **options):
        
        country, created = Region.objects.update_or_create(
            source="MDB",
            source_code="ZA",
            defaults={
                "name": "South Africa",
                "slug": "south-africa",
                "region_type": "country",
                "parent": None,
                "is_active": True, 
            }
        )
        
        if created:
            self.stdout.write(
                self.style.SUCCESS(
                        f"Created country: {country.name}" 
                        )
                )
            
        else:
            self.stdout.write(
                self.style.WARNING(
                    f"Country already exists: {country.name}"
                )
            )