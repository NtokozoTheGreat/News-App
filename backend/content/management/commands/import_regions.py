from django.core.management.base import BaseCommand, CommandError
from content.models import Region
from dbfread import DBF
from django.conf import settings
from django.db import transaction
from pathlib import Path
from zipfile import ZipFile
import tempfile
import csv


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

        zip_path = (
            Path(settings.BASE_DIR).parent
            / "datasets"
            / "MDBDistrictMunicipalities2026.zip"
        )

        if not zip_path.exists():
            
            raise CommandError(
                f"Municipality dataset not found: {zip_path}"
            )

        with tempfile.TemporaryDirectory() as temp_dir:

            with ZipFile(zip_path, "r") as archive:

                dbf_name = (
                    "MDBDistrictMunicipalities2026/"
                    "MDBDistrictMunicipalities2026.dbf"
                )

                dbf_path = archive.extract(
                    dbf_name,
                    temp_dir
                )

            table = DBF(
                dbf_path,
                load=True,
                char_decode_errors="ignore"
            )

            municipality_types = {
                "District Municipality": "district_municipality",
                "Metropolitan Municipality": "metropolitan_municipality",
            }
            
            province_lookup = {
                province.name.strip().casefold(): province
                for province in Region.objects.filter(
                    region_type="province"
                )
            }

            created_count = 0
            updated_count = 0

            with transaction.atomic():

                for record in table:

                    province_name = record["PROVINCE"].strip()
                    municipality_name = record["DISTRICT_N"].strip()
                    municipality_code = record["DISTRICT"].strip()
                    category = record["CATEGORY_N"].strip()

                    province = province_lookup.get(
                        province_name.casefold()
                    )

                    if province is None:
                        raise CommandError(
                            f"Province not found: {province_name}"
                        )

                    region_type = municipality_types.get(category)

                    if region_type is None:
                        raise CommandError(
                            f"Unknown municipality category: {category}"
                        )

                    municipality, created = (
                        Region.objects.update_or_create(
                            source="MDB",
                            source_code=municipality_code,
                            defaults={
                                "name": municipality_name,
                                "region_type": region_type,
                                "parent": province,
                                "is_active": True,
                            }
                        )
                    )

                    if created:
                        created_count += 1
                    else:
                        updated_count += 1

            self.stdout.write(
                self.style.SUCCESS(
                    f"Municipalities imported successfully. "
                    f"Created: {created_count}, "
                    f"Updated: {updated_count}"
                )
            )

        csv_path = (
            Path(settings.BASE_DIR).parent
            / "datasets"
            / "MDB_Local_Municipalities_2026.csv"
        )

        if not csv_path.exists():
            raise CommandError(
                f"Local municipality dataset not found: {csv_path}"
            )

        with open(
            csv_path,
            "r",
            encoding="utf-8-sig",
            newline=""
        ) as file:

            reader = csv.DictReader(file)

            local_records = [
                record for record in reader
                if record["CAT2"].strip() == "Local Municipality"
            ]

        district_lookup = {
            district.source_code: district
            for district in Region.objects.filter(
                source="MDB",
                region_type="district_municipality"
            )
        }

        local_created_count = 0
        local_updated_count = 0

        with transaction.atomic():

            for record in local_records:

                municipality_name = record["MUNICNAME"].strip()
                municipality_code = record["CAT_B"].strip()
                district_code = record["DISTRICT"].strip()
                district_name = record["DISTRICT_N"].strip()

                if not municipality_name or not municipality_code:
                    raise CommandError(
                        "Local municipality has a missing name or code."
                    )

                district = district_lookup.get(district_code)

                if district is None:
                    raise CommandError(
                        f"District municipality not found: {district_code}"
                    )

                if district.name.strip().casefold() != district_name.casefold():
                    raise CommandError(
                        f"District name mismatch for code {district_code}: "
                        f"CSV has '{district_name}', database has "
                        f"'{district.name}'."
                    )

                municipality, created = (
                    Region.objects.update_or_create(
                        source="MDB",
                        source_code=municipality_code,
                        defaults={
                            "name": municipality_name,
                            "region_type": "local_municipality",
                            "parent": district,
                            "is_active": True,
                        }
                    )
                )

                if created:
                    local_created_count += 1
                else:
                    local_updated_count += 1
                    
                if len(local_records) != 205:
                    raise CommandError(
                        f"Expected 205 local municipalities, "
                        f"but found {len(local_records)}."
                    )

        self.stdout.write(
            self.style.SUCCESS(
                f"Local municipalities imported successfully. "
                f"Created: {local_created_count}, "
                f"Updated: {local_updated_count}"
            )
        )
