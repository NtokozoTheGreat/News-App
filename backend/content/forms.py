
from django import forms
from django.core.exceptions import ValidationError
from django.db.models import Q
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

        if self.instance.pk and self.instance.publisher_membership_id:
            memberships = PublisherMembership.objects.filter(
                journalist=journalist
            ).filter(
                Q(status="active")
                | Q(pk=self.instance.publisher_membership_id)
            )

        self.fields["publisher_membership"].queryset = (
            memberships.select_related("publisher").order_by(
                "publisher__name"
            )
        )

        self.fields["publisher_membership"].required = False
        self.fields["publisher_membership"].empty_label = (
            "Independent article"
        )

    def clean_publisher_membership(self):
        membership = self.cleaned_data.get("publisher_membership")

        if membership is None:
            return None

        if membership.journalist_id != self.journalist.pk:
            raise ValidationError(
                "You cannot publish an article using another "
                "journalist's publisher membership."
            )

        if membership.status != "active":
            is_original_membership = (
                self.instance.pk
                and membership.pk == self.instance.publisher_membership_id
            )

            if not is_original_membership:
                raise ValidationError(
                    "You can only select an active publisher membership."
                )
                
        return membership

    def clean(self):

        cleaned_data = super().clean()

        image_count = cleaned_data.get("image_count")

        image_1 = cleaned_data.get("image_1")
        image_2 = cleaned_data.get("image_2")
        image_3 = cleaned_data.get("image_3")

        if image_count == 1:
            if not image_1:
                self.add_error(
                    "image_1",
                    "You must upload at least one image."
                )

            if image_2:
                self.add_error(
                    "image_2",
                    "You selected 1 image but uploaded more."
                )

            if image_3:
                self.add_error(
                    "image_3",
                    "You selected 1 image but uploaded more."
                )
                
        elif image_count == 2:
            if not image_1:
                self.add_error(
                    "image_1",
                    "You must upload the first image."
                )

            if not image_2:
                self.add_error(
                    "image_2",
                    "You must upload the second image."
                )

            if image_3:
                self.add_error(
                    "image_3",
                    "You selected 2 images but uploaded 3."
                )

        elif image_count == 3:
            if not image_1:
                self.add_error(
                    "image_1",
                    "You must upload the first image."
                )

            if not image_2:
                self.add_error(
                    "image_2",
                    "You must upload the second image."
                )

            if not image_3:
                self.add_error(
                    "image_3",
                    "You must upload the third image."
                )

        return cleaned_data

    def clean_title(self):
        
        title = self.cleaned_data.get("title", "").strip()

        if not title:
            raise ValidationError("An article title is required.")

        return title

    def clean_summary(self):
        
        return self.cleaned_data.get("summary", "").strip()

    def clean_section_1(self):
        
        section = self.cleaned_data.get("section_1", "").strip()

        if not section:
            raise ValidationError("The first article section is required.")

        return section

    def clean_section_2(self):
        
        return self.cleaned_data.get("section_2", "").strip()