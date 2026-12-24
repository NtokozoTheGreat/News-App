from django.core.management.base import BaseCommand
from django.db import transaction

from content.models import Category


class Command(BaseCommand):

    help = "Import the initial news categories"

    def handle(self, *args, **options):

        categories = [
            "Politics",
            "Business & Economy",
            "Crime & Justice",
            "Education",
            "Health",
            "Technology",
            "Sports",
            "Entertainment",
            "Lifestyle",
            "Environment",
            "International",
            "Community",
        ]

        created_count = 0
        existing_count = 0

        with transaction.atomic():

            for name in categories:

                category, created = Category.objects.get_or_create(
                    name=name
                )

                if created:
                    created_count += 1
                else:
                    existing_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Category import complete. "
                f"Created: {created_count}, "
                f"Already existed: {existing_count}"
            )
        )