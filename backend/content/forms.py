
from django import forms
from django.core.exceptions import ValidationError

from .models import Article, Category, Region
from organisations.models import PublisherMembership


class CategoryForm(forms.ModelForm):

    class Meta:
        model = Category
        fields = ["name"]


class ArticleForm(forms.ModelForm):

    class Meta:
        model = Article
        fields = [
            "title",
            "summary",
            "section_1",
            "section_2",
            "image_count",
            "layout",
            "image_1",
            "image_2",
            "image_3",
            "category",
            "region",
            "publisher_membership",
        ]

    def __init__(self, *args, journalist, **kwargs):
        
        super().__init__(*args, **kwargs)

        self.journalist = journalist
        self.original_membership_id = self.instance.publisher_membership_id

        regions = Region.objects.filter(is_active=True)

        if self.instance.pk and self.instance.region_id:
            regions = regions | Region.objects.filter(
                pk=self.instance.region_id
            )

        self.fields["region"].queryset = regions.order_by("name")

        memberships = PublisherMembership.objects.filter(
            journalist=journalist,
            status="active"
        )

        if self.original_membership_id:
            memberships = memberships | PublisherMembership.objects.filter(
                pk=self.original_membership_id
            )

        self.fields["publisher_membership"].queryset = memberships.order_by(
            "publisher__name"
        )

        self.fields["publisher_membership"].required = False
        self.fields["publisher_membership"].empty_label = "Independent article"

    def clean_publisher_membership(self):
        
        membership = self.cleaned_data.get("publisher_membership")

        if self.instance.pk and self.original_membership_id:
            if (
                membership is None
                or membership.pk != self.original_membership_id
            ):
                raise ValidationError(
                    "An article cannot be transferred to another publisher "
                    "or changed into an independent article."
                )

        if membership and membership.journalist_id != self.journalist.pk:
            raise ValidationError(
                "You cannot use another journalist's publisher membership."
            )

        if membership and membership.status != "active":
            if membership.pk != self.original_membership_id:
                raise ValidationError(
                    "You can only select an active publisher membership."
                )

        return membership

    def clean(self):
        cleaned_data = super().clean()

        image_count = cleaned_data.get("image_count")

        if image_count is None:
            return cleaned_data

        for number in range(1, 4):
            field = f"image_{number}"
            image = cleaned_data.get(field)

            if number <= image_count and not image:
                self.add_error(field, "This image is required.")

            elif number > image_count and image:
                self.add_error(
                    field,
                    f"You selected {image_count} image(s) but uploaded more."
                )

        return cleaned_data
