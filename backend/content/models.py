from django.db import models
from django.core.exceptions import ValidationError
from django.utils.text import slugify
from users.utils.validators import validate_image_upload
# Create your models here.


def generate_unique_slug(instance, value):
    """
    Generate a unique slug for a model instance.

    Example:
    breaking-news
    breaking-news-2
    breaking-news-3
    """

    base_slug = slugify(value)
    slug = base_slug
    counter = 2

    model_class = instance.__class__

    while model_class.objects.filter(
        slug=slug
    ).exclude(
        pk=instance.pk
    ).exists():

        slug = f"{base_slug}-{counter}"
        counter += 1

    return slug


def set_publishing_role_snapshot(instance):
    """
    Store the journalist's publisher role when the content
    is first associated with a publisher membership.

    The snapshot will not change after it has been set.
    """

    if (
        instance.publisher_membership
        and not instance.publishing_role_snapshot
    ):
        instance.publishing_role_snapshot = (
            instance.publisher_membership.role
        )


class Category(models.Model):

    name = models.CharField(
        max_length=100,
        unique=True
    )

    slug = models.SlugField(
        unique=True,
        blank=True
    )

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = generate_unique_slug(
                self,
                self.name
            )

        super().save(*args, **kwargs)

    def __str__(self):
        return self.name

    class Meta:
        verbose_name_plural = "categories"


class Region(models.Model):

    REGION_TYPES = [
        ("country", "Country"),
        ("province", "Province"),
        ("district_municipality", "District Municipality"),
        ("local_municipality", "Local Municipality"),
        ("metropolitan_municipality", "Metropolitan Municipality"),
        ("main_place", "Main Place / City / Town"),
        ("sub_place", "Sub-place / Locality")
    ]
    
    name = models.CharField(max_length=100)

    slug = models.SlugField(unique=True, blank=True)
    
    region_type = models.CharField(max_length=30, choices=REGION_TYPES, default="country")
    
    parent = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="children"
    )
    
    source = models.CharField(max_length=50, blank=True)
    
    source_code = models.CharField(max_length=100, blank=True, null=True)
    
    is_active = models.BooleanField(default=True)
    
    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["source", "source_code"],
                condition=models.Q(
                    source__gt="",
                    source_code__gt=""
                ),
                name="unique_region_source_code"
            )
        ]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = generate_unique_slug(
                self,
                self.name
            )

        super().save(*args, **kwargs)
        
    def clean(self):
        super().clean()

        parent = self.parent

        while parent is not None:
            if self.pk and parent.pk == self.pk:
                raise ValidationError(
                    "A region cannot be its own parent or descendant."
                )

            parent = parent.parent

    def __str__(self):
        return self.name


class Article(models.Model):

    IMAGE_COUNT_CHOICES = [
        (1, "1 Image"),
        (2, "2 Images"),
        (3, "3 Images"),
    ]

    LAYOUT_CHOICES = [
        ("a", "Layout A"),
        ("b", "Layout B"),
    ]

    STATUS_CHOICES = [
        ("draft", "Draft"),
        ("review", "Under Review"),
        ("changes_requested", "Changes_Requested"),
        ("approved", "Approved"),
        ("published", "Published"),
    ]

    title = models.CharField(max_length=255)

    slug = models.SlugField(unique=True, blank=True)

    summary = models.TextField(blank=True)

    section_1 = models.TextField()

    section_2 = models.TextField(blank=True)

    image_count = models.PositiveSmallIntegerField(choices=IMAGE_COUNT_CHOICES,default=1)

    layout = models.CharField(max_length=1, choices=LAYOUT_CHOICES, default="a")

    image_1 = models.ImageField(upload_to="uploads/articles/", blank=True, null=True, validators=[validate_image_upload])

    image_2 = models.ImageField(upload_to="uploads/articles/", blank=True, null=True, validators=[validate_image_upload])

    image_3 = models.ImageField(upload_to="uploads/articles/", blank=True, null=True, validators=[validate_image_upload])

    journalist = models.ForeignKey("users.JournalistProfile", on_delete=models.SET_NULL, null=True, related_name="articles")
    
    editor = models.ForeignKey("users.JournalistProfile", on_delete=models.SET_NULL, null=True, blank=True, related_name="assigned_articles")

    publisher_membership = models.ForeignKey("organisations.PublisherMembership", on_delete=models.PROTECT, null=True, blank=True, related_name="articles")

    publishing_role_snapshot = models.CharField(max_length=20, blank=True, null=True, editable=False)

    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, related_name="articles")

    region = models.ForeignKey(Region, on_delete=models.SET_NULL, null=True, related_name="articles")

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="draft")

    submitted_at = models.DateTimeField(null=True, blank=True)

    published_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    def clean(self):

        if self.image_count >= 1 and not self.image_1:
            raise ValidationError(
                "This article requires at least one image."
            )

        if self.image_count >= 2 and not self.image_2:
            raise ValidationError(
                "You selected 2 or more images. "
                "Please upload image 2."
            )

        if self.image_count == 3 and not self.image_3:
            raise ValidationError(
                "You selected 3 images. "
                "Please upload image 3."
            )

        if self.image_count == 1 and (
            self.image_2 or self.image_3
        ):
            raise ValidationError(
                "You selected a 1-image layout."
            )

        if self.image_count == 2 and self.image_3:
            raise ValidationError(
                "You selected a 2-image layout."
            )

        if (
            self.publisher_membership
            and self.publisher_membership.journalist
            != self.journalist
        ):
            raise ValidationError(
                "The selected publisher membership "
                "does not belong to this journalist."
            )
            
        if self.editor:
            if not self.publisher_membership:
                raise ValidationError(
                    "Independent articles cannot have an assigned publisher editor."
                )

            editor_membership = self.publisher_membership.publisher.memberships.filter(
                journalist=self.editor,
                status="active",
                role="editor"
            ).exists()

            if not editor_membership:
                raise ValidationError(
                    "The assigned editor must be an active editor "
                    "belonging to the same publisher."
                )

    @property
    def publisher(self):
        if self.publisher_membership:
            return self.publisher_membership.publisher

        return None

    @property
    def publishing_role(self):
        return self.publishing_role_snapshot

    @property
    def template_name(self):
        return (
            f"content/layouts/"
            f"{self.image_count}_image_{self.layout}.html"
        )


    def save(self, *args, **kwargs):

        if not self.slug:
            self.slug = generate_unique_slug(
                self,
                self.title
            )

        set_publishing_role_snapshot(self)

        super().save(*args, **kwargs)

    def __str__(self):
        return self.title


class ArticleReview(models.Model):
    
    DECISION_CHOICES = [
        ("changes_requested", "Changes_Requested"),
        ("approved", "Approved"),
    ]

    article = models.ForeignKey(Article, on_delete=models.CASCADE, related_name="reviews")

    reviewer = models.ForeignKey("users.JournalistProfile", on_delete=models.SET_NULL, null=True, blank=True,related_name="article_reviews")

    reviewer_membership = models.ForeignKey(
        "organisations.PublisherMembership",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="article_reviews"
    )

    decision = models.CharField(max_length=20, choices=DECISION_CHOICES)

    feedback = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    
    def clean(self):

        if not self.article_id:
            raise ValidationError(
                "A review must belong to an article."
            )

        if not self.reviewer_id:
            raise ValidationError(
                "A reviewer is required."
            )

        if not self.article.publisher_membership:

            if self.reviewer != self.article.journalist:
                raise ValidationError(
                    "Independent journalists can only "
                    "review their own articles."
                )

            if self.reviewer_membership:
                raise ValidationError(
                    "Independent reviews cannot have "
                    "a publisher membership."
                )

        else:

            if not self.reviewer_membership:
                raise ValidationError(
                    "A publisher membership is required "
                    "to review publisher articles."
                )

            membership = self.reviewer_membership

            if membership.journalist != self.reviewer:
                raise ValidationError(
                    "The reviewer and membership "
                    "must belong to the same journalist."
                )

            if membership.publisher != self.article.publisher:
                raise ValidationError(
                    "The reviewer must belong to "
                    "the article's publisher."
                )

            if not membership.can_review_articles():
                raise ValidationError(
                    "Only active editors and publisher "
                    "admins can review publisher articles."
                )

        if self.decision == "changes_requested" and not self.feedback.strip():
            raise ValidationError(
                "Feedback is required when requesting changes."
            )

    def __str__(self):
        return (
            f"{self.article.title} - "
            f"{self.get_decision_display()}-"
            f"{self.created_at}"
        )
        

class ArticlePublicationDecision(models.Model):

    DECISION_CHOICES = [
        ("published", "Published"),
        ("declined", "Publication Declined"),
    ]

    article = models.ForeignKey(Article, on_delete=models.CASCADE, related_name="publication_decisions")

    decided_by = models.ForeignKey(
        "users.JournalistProfile",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="publication_decisions"
    )

    publisher_membership = models.ForeignKey(
        "organisations.PublisherMembership",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="publication_decisions"
    )

    decision = models.CharField(max_length=20, choices=DECISION_CHOICES)

    explanation = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    
    def clean(self):

        if not self.article_id:
            raise ValidationError(
                "A publication decision must belong to an article."
            )

        if not self.decided_by_id:
            raise ValidationError(
                "The person making the decision is required."
            )

        if not self.article.publisher_membership:
            raise ValidationError(
                "Independent articles do not require "
                "publisher publication decisions."
            )

        if not self.publisher_membership:
            raise ValidationError(
                "A publisher membership is required."
            )

        membership = self.publisher_membership

        if membership.journalist != self.decided_by:
            raise ValidationError(
                "The decision maker and membership "
                "must belong to the same journalist."
            )

        if membership.publisher != self.article.publisher:
            raise ValidationError(
                "The decision maker must belong to "
                "the article's publisher."
            )

        if not membership.can_publish_articles():
            raise ValidationError(
                "Only an active publisher admin "
                "can make publication decisions."
            )

        if self.article.status != "approved":
            raise ValidationError(
                "Only editorially approved articles "
                "can receive publication decisions."
            )

        if (
            self.decision == "declined"
            and not self.explanation.strip()
        ):
            raise ValidationError(
                "An explanation is required when declining publication."
            )

    def __str__(self):
        return (
            f"{self.article.title} - "
            f"{self.get_decision_display()}"
        )

    
class Newsletter(models.Model):

    title = models.CharField(
        max_length=200
    )

    slug = models.SlugField(
        unique=True,
        blank=True
    )

    description = models.TextField()

    journalist = models.ForeignKey(
        "users.JournalistProfile",
        on_delete=models.SET_NULL,
        null=True,
        related_name="newsletters"
    )

    publisher_membership = models.ForeignKey(
        "organisations.PublisherMembership",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="newsletters"
    )

    publishing_role_snapshot = models.CharField(
        max_length=20,
        blank=True,
        null=True,
        editable=False
    )

    category = models.ForeignKey(
        Category,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="newsletters"
    )

    region = models.ForeignKey(
        Region,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="newsletters"
    )

    image = models.ImageField(
        upload_to="uploads/newsletters/",
        blank=True,
        null=True
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    def clean(self):

        if (
            self.publisher_membership
            and self.publisher_membership.journalist
            != self.journalist
        ):
            raise ValidationError(
                "The selected publisher membership "
                "does not belong to this journalist."
            )

    @property
    def publisher(self):
        if self.publisher_membership:
            return self.publisher_membership.publisher

        return None

    @property
    def publishing_role(self):
        return self.publishing_role_snapshot

    def save(self, *args, **kwargs):

        if not self.slug:
            self.slug = generate_unique_slug(
                self,
                self.title
            )

        set_publishing_role_snapshot(self)

        super().save(*args, **kwargs)

    def __str__(self):
        return self.title


class ShortVideo(models.Model):

    title = models.CharField(
        max_length=200
    )

    video = models.FileField(
        upload_to="uploads/short_videos/"
    )

    description = models.TextField(
        blank=True
    )

    journalist = models.ForeignKey(
        "users.JournalistProfile",
        on_delete=models.SET_NULL,
        null=True,
        related_name="short_videos"
    )

    publisher_membership = models.ForeignKey(
        "organisations.PublisherMembership",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="short_videos"
    )

    publishing_role_snapshot = models.CharField(
        max_length=20,
        blank=True,
        null=True,
        editable=False
    )

    duration_seconds = models.PositiveIntegerField(
        editable=False,
        null=True,
        blank=True
    )

    region = models.ForeignKey(
        Region,
        on_delete=models.SET_NULL,
        null=True,
        related_name="short_videos"
    )

    category = models.ForeignKey(
        Category,
        on_delete=models.SET_NULL,
        null=True,
        related_name="short_videos"
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    def clean(self):

        if (
            self.duration_seconds is not None
            and self.duration_seconds > 300
        ):
            raise ValidationError(
                "Short videos cannot be longer than 5 minutes."
            )

        if (
            self.publisher_membership
            and self.publisher_membership.journalist
            != self.journalist
        ):
            raise ValidationError(
                "The selected publisher membership "
                "does not belong to this journalist."
            )

    @property
    def publisher(self):
        if self.publisher_membership:
            return self.publisher_membership.publisher

        return None

    @property
    def publishing_role(self):
        return self.publishing_role_snapshot

    def save(self, *args, **kwargs):

        set_publishing_role_snapshot(self)

        super().save(*args, **kwargs)

    def __str__(self):
        return self.title


class LiveStream(models.Model):

    STATUS_CHOICES = [
        ("scheduled", "Scheduled"),
        ("live", "Live"),
        ("ended", "Ended"),
    ]

    title = models.CharField(
        max_length=200
    )

    description = models.TextField(
        blank=True
    )

    journalist = models.ForeignKey(
        "users.JournalistProfile",
        on_delete=models.SET_NULL,
        null=True,
        related_name="live_streams"
    )

    publisher_membership = models.ForeignKey(
        "organisations.PublisherMembership",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="live_streams"
    )

    publishing_role_snapshot = models.CharField(
        max_length=20,
        blank=True,
        null=True,
        editable=False
    )

    stream_url = models.URLField()

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="scheduled"
    )

    region = models.ForeignKey(
        Region,
        on_delete=models.SET_NULL,
        null=True,
        related_name="live_streams"
    )

    category = models.ForeignKey(
        Category,
        on_delete=models.SET_NULL,
        null=True,
        related_name="live_streams"
    )

    scheduled_for = models.DateTimeField(
        null=True,
        blank=True
    )

    started_at = models.DateTimeField(
        null=True,
        blank=True
    )

    ended_at = models.DateTimeField(
        null=True,
        blank=True
    )

    def clean(self):

        if (
            self.publisher_membership
            and self.publisher_membership.journalist
            != self.journalist
        ):
            raise ValidationError(
                "The selected publisher membership "
                "does not belong to this journalist."
            )

    @property
    def publisher(self):
        if self.publisher_membership:
            return self.publisher_membership.publisher

        return None

    @property
    def publishing_role(self):
        return self.publishing_role_snapshot

    def save(self, *args, **kwargs):

        set_publishing_role_snapshot(self)

        super().save(*args, **kwargs)

    def __str__(self):
        return self.title