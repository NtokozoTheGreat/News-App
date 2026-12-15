from django.db import models
from django.db.models import Q
from django.conf import settings
# Create your models here.


class Publisher(models.Model):

    VERIFICATION_CHOICES = [
        ("unverified", "Unverified"),
        ("pending", "Verification pending"),
        ("verified", "Verified"),
        ("rejected", "Verification rejected"),
    ]

    name = models.CharField(max_length=200, unique=True)

    description = models.TextField(blank=True)

    logo = models.ImageField(upload_to="uploads/publishers/", blank=True, null=True)

    email = models.EmailField(blank=True)

    phone_number = models.CharField(max_length=30, blank=True)

    website = models.URLField(blank=True)

    region = models.ForeignKey("content.Region", on_delete=models.SET_NULL, null=True, blank=True, related_name="publishers")

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    verification_status = models.CharField(max_length=20, choices=VERIFICATION_CHOICES, default="unverified")

    def __str__(self):
        return self.name


class PublisherMembership(models.Model):

    ROLE_CHOICES = [
        ("journalist", "Journalist"),
        ("editor", "Editor"),
        ("admin", "Publisher Admin"),
    ]

    STATUS_CHOICES = [
        ("pending", "Pending approval"),
        ("active", "Active"),
        ("inactive", "Inactive"),
        ("rejected", "Rejected"),
    ]

    REQUEST_CHOICES = [
        ("join", "Join request"),
        ("leave", "Leave request"),
    ]

    journalist = models.ForeignKey("users.JournalistProfile", on_delete=models.CASCADE, related_name="publisher_memberships")

    publisher = models.ForeignKey(Publisher, on_delete=models.CASCADE, related_name="memberships")

    role = models.CharField(max_length=20, choices=ROLE_CHOICES)
    
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="pending")

    pending_request = models.CharField(max_length=20, choices=REQUEST_CHOICES, default="join")

    joined_at = models.DateTimeField(auto_now_add=True)
    
    left_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(
                fields=["journalist", "publisher"],
                name="unique_journalist_publisher_membership",
            )
        ]

    def can_submit_articles(self):
        return (self.status == "active" and self.role in [
            "journalist",
            "editor",
            "admin",
        ]
        )

    def can_review_articles(self):
        return (self.status == "active" and self.role in [
            "editor",
            "admin",
        ]
        )

    def can_approve_articles(self):
        return (self.status == "active" and self.role in [
            "editor",
            "admin",
        ]
        )

    def can_publish_articles(self):
        return (
            self.status == "active"
            and self.role == "admin"
        )

    def can_manage_members(self):
        return (self.status == "active" and self.role == "admin")

    def __str__(self):
        return (
            f"{self.journalist} - "
            f"{self.publisher} - "
            f"{self.role}"
        )


class MembershipRequest(models.Model):

    REQUEST_CHOICES = [
        ("join", "Join request"),
        ("leave", "leave request"),
    ]

    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("approved", "Approved"),
        ("rejected", "Rejected"),
        ("cancelled", "Cancelled"),
    ]

    membership = models.ForeignKey(PublisherMembership, on_delete=models.SET_NULL, null=True, blank=True, related_name="requests")
    
    journalist = models.ForeignKey("users.JournalistProfile", on_delete=models.CASCADE, related_name="membership_requests", null=True, blank=True)
    
    publisher = models.ForeignKey(Publisher, on_delete=models.CASCADE, related_name="membership_requests", null=True, blank=True)
    
    request_type = models.CharField(max_length=10, choices=REQUEST_CHOICES)
    
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="pending")

    requested_at = models.DateTimeField(auto_now_add=True)
    
    reviewed_at = models.DateTimeField(null=True, blank=True)
    
    reviewed_by = models.ForeignKey("users.JournalistProfile", on_delete=models.SET_NULL, null=True, blank=True, related_name="reviewed_membership_requests",)

    class Meta:
        
        constraints = [models.UniqueConstraint(
            fields=["membership"],
            condition=Q(status="pending"),
            name="unique_pending_membership_request",
        )
        ]
        
        ordering = ["-requested_at"]
        
    def __str__(self):
        return (
            f"{self.request_type.title()} request: "
            f"{self.membership} ({self.status})"
        )


class AdministrativeCorrection(models.Model):

    FIELD_CHOICES = [
        ("role", "Membership role"),
        ("status", "Membership status")
    ]
    
    membership = models.ForeignKey(PublisherMembership, on_delete=models.SET_NULL, null=True, blank=True, related_name="administrative_corrections")
    
    membership_reference = models.CharField(max_length=255)
    
    field_corrected = models.CharField(max_length=20, choices=FIELD_CHOICES)
    
    previous_value = models.CharField(max_length=20)
    
    new_value = models.CharField(max_length=20)
    
    reason = models.TextField()
    
    publisher_reference = models.CharField(max_length=225, null=True, blank=True)
    
    journalist_reference = models.CharField(max_length=225, null=True, blank=True)
    
    corrected_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="administrative_corrections")
    
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        
        ordering = ["-created_at"]
        
    def __str__(self):
        
        return (f"{self.field_corrected} correction for {self.membership_reference}")
    

class AdministrativeCorrectionReversal(models.Model):

    original_correction = models.OneToOneField(AdministrativeCorrection, on_delete=models.PROTECT, related_name="reversal")

    membership = models.ForeignKey(PublisherMembership, on_delete=models.SET_NULL, null=True, blank=True, related_name="administrative_reversals")
    
    membership_reference = models.CharField(max_length=223)
    
    publisher_reference = models.CharField(max_length=223, null=True, blank=True)
    
    journalist_reference = models.CharField(max_length=223, null=True, blank=True)
    
    field_corrected = models.CharField(max_length=20)
    
    previous_value = models.CharField(max_length=20)
    
    restored_value = models.CharField(max_length=20)
    
    reason = models.TextField()
    
    reversed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="administrative_correction_revesals")
    
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        
        ordering = ["-created_at"]
        
    def __str__(self):
        
        return f"revesal of correction #{self.original_correction.pk}"
