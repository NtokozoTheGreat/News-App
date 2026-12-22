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
            
        provinces = [
            ("Eastern Cape", "ZA-EC"),
            ("Free State", "ZA-FS"),
            ("Gauteng", "ZA-GP"),
            ("KwaZulu-Natal", "ZA-KZN"),
            ("Limpopo", "ZA-LP"),
            ("Mpumalanga", "ZA-MP"),
            ("Northern Cape", "ZA-NC"),
            ("North West", "ZA-NW"),
            ("Western Cape", "ZA-WC"),
        ]
        
        for name, code in provinces:
            
            province, created = Region.objects.update_or_create(
                source="ISO3166-2",
                source_code=code,
                defaults={
                    "name": name,
                    "slug": name.lower().replace(" ", "-"),
                    "region_type": "province",
                    "parent": country,
                    "is_active": True,
                }
            )
            
            if created:
                self.stdout.write(
                    self.style.SUCCESS(
                        f"Created province: {province.name}"
                    )
                )
            
            else:
                self.stdout.write(
                    self.style.WARNING(
                        f"Province already exists: {province.name}"
                    )
                )