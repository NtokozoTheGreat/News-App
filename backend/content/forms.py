
from django import forms
from django.core.exceptions import ValidationError
from django.db.models import Q
from .models import Article, Category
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

        memberships = PublisherMembership.objects.filter(
            journalist=journalist,
            status="active"
        )

        # When editing an existing article, retain its original
        # publisher membership even if it is now inactive.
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
