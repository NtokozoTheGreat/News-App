from django.test import TestCase
from django.contrib.auth.models import User
from django.urls import reverse, resolve
from organisations.models import Publisher, PublisherMembership, AdministrativeCorrection, AdministrativeCorrectionReversal
from users.models import JournalistProfile
from django.http import HttpResponse
from django.contrib.messages import get_messages

# Create your tests here.


class CreateAdministrativeCorrectionTests(TestCase):
    
    def setUp(self):
        
        self.superuser = User.objects.create_superuser(
            username="superadmin",
            email="superadmin@example.com",
            password="testpassword123"
        )

        self.admin_user = User.objects.create_user(
            username="publisheradmin",
            password="testpassword123"
        )

        self.journalist_user = User.objects.create_user(
            username="journalist",
            password="testpassword123"
        )

        self.admin_profile = JournalistProfile.objects.create(user=self.admin_user)

        self.journalist_profile = JournalistProfile.objects.create(user=self.journalist_user)

        self.publisher = Publisher.objects.create(name="Test Publisher")

        self.admin_membership = PublisherMembership.objects.create(
            journalist=self.admin_profile,
            publisher=self.publisher,
            role="admin",
            status="active"
        )

        self.journalist_membership = PublisherMembership.objects.create(
            journalist=self.journalist_profile,
            publisher=self.publisher,
            role="journalist",
            status="active"
        )

        self.url = reverse("organisations:create_administrative_correction")
        
    def test_anonymous_user_is_redirected_to_login(self):
        
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response.url)
        
    def test_non_superuser_cannot_access_view(self):
        
        self.client.login(
            username="publisheradmin",
            password="testpassword123"
        )

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            response.url,
            "/accounts/login/?next=/organisations/administrative-corrections/create/"
        )
        
    def test_superuser_can_access_view(self):
        
        self.client.login(
            username="superadmin",
            password="testpassword123"
        )

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertIn("form", response.context)
    
    def test_get_request_does_not_create_correction(self):
        
        self.client.login(
            username="superadmin",
            password="testpassword123"
        )

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(AdministrativeCorrection.objects.count(), 0)
        
    def test_superuser_can_correct_membership_role(self):
        self.client.login(
            username="superadmin",
            password="testpassword123"
        )

        response = self.client.post(self.url, {
            "membership": self.journalist_membership.pk,
            "field_corrected": "role",
            "new_value": "editor",
            "reason": "Correcting an incorrectly assigned membership role."
        })

        self.assertEqual(response.status_code, 302)

        self.journalist_membership.refresh_from_db()

        self.assertEqual(self.journalist_membership.role, "editor")

        correction = AdministrativeCorrection.objects.get()

        self.assertEqual(correction.membership, self.journalist_membership)
        self.assertEqual(correction.field_corrected, "role")
        self.assertEqual(correction.previous_value, "journalist")
        self.assertEqual(correction.new_value, "editor")
        self.assertEqual(correction.corrected_by, self.superuser)
        
    def test_superuser_can_correct_membership_status(self):
        
        self.client.login(
            username="superadmin",
            password="testpassword123"
        )

        response = self.client.post(self.url, {
            "membership": self.journalist_membership.pk,
            "field_corrected": "status",
            "new_value": "inactive",
            "reason": "Correcting an incorrectly assigned membership status."
        })

        self.assertEqual(response.status_code, 302)

        self.journalist_membership.refresh_from_db()

        self.assertEqual(self.journalist_membership.status, "inactive")
        self.assertIsNotNone(self.journalist_membership.left_at)

        correction = AdministrativeCorrection.objects.get()

        self.assertEqual(correction.previous_value, "active")
        self.assertEqual(correction.new_value, "inactive")
        self.assertEqual(correction.corrected_by, self.superuser)
        
    def test_invalid_field_choice_does_not_create_correction(self):
        
        self.client.login(
            username="superadmin",
            password="testpassword123"
        )

        response = self.client.post(self.url, {
            "membership": self.journalist_membership.pk,
            "field_corrected": "username",
            "new_value": "editor",
            "reason": "Testing invalid field choice."
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(AdministrativeCorrection.objects.count(), 0)
        
    def test_blank_reason_does_not_create_correction(self):
        
        self.client.login(
            username="superadmin",
            password="testpassword123"
        )

        response = self.client.post(self.url, {
            "membership": self.journalist_membership.pk,
            "field_corrected": "role",
            "new_value": "editor",
            "reason": "   "
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(AdministrativeCorrection.objects.count(), 0)
        
    def test_cannot_remove_last_active_admin(self):
        
        self.client.login(
            username="superadmin",
            password="testpassword123"
        )

        response = self.client.post(self.url, {
            "membership": self.admin_membership.pk,
            "field_corrected": "role",
            "new_value": "editor",
            "reason": "Testing last active admin protection."
        })

        self.assertEqual(response.status_code, 200)

        self.admin_membership.refresh_from_db()

        self.assertEqual(self.admin_membership.role, "admin")
        self.assertEqual(AdministrativeCorrection.objects.count(), 0)
        
    def test_cannot_assign_existing_value(self):
        
        self.client.login(
            username="superadmin",
            password="testpassword123"
        )

        response = self.client.post(self.url, {
            "membership": self.journalist_membership.pk,
            "field_corrected": "role",
            "new_value": "journalist",
            "reason": "Testing unchanged value protection."
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(AdministrativeCorrection.objects.count(), 0)

       
class AdministrativeCorrectionHistoryTests(TestCase):
    
    def setUp(self):
        
        self.superuser = User.objects.create_superuser(
            username="superadmin",
            email="superadmin@example.com",
            password="testpassword123"
        )
        
        self.admin_user = User.objects.create_user(
            username="publisheradmin",
            password="testpassword123"
        )
        
        self.journalist_user = User.objects.create_user(
            username="journalist",
            password="testpassword123"
        )
        
        self.admin_profile = JournalistProfile.objects.create(user=self.admin_user)
        
        self.journalist_profile = JournalistProfile.objects.create(user=self.journalist_user)

        self.publisher = Publisher.objects.create(name="Test Publisher")

        self.admin_membership = PublisherMembership.objects.create(
            journalist=self.admin_profile,
            publisher=self.publisher,
            role="admin",
            status="active"
        )
        
        self.journalist_membership = PublisherMembership.objects.create(
            journalist=self.journalist_profile,
            publisher=self.publisher,
            role="journalist",
            status="active"
        )
        
        self.url = reverse("organisations:administrative_correction_history")
        
    def test_cannot_correct_nonexistent_membership(self):

        self.client.login(username="superadmin", password="testpassword123")

        response = self.client.post(self.url, {
            "membership": 99999,
            "field_corrected": "role",
            "new_value": "editor",
            "reason": "Testing nonexistent membership."
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(AdministrativeCorrection.objects.count(), 0)
        self.assertTrue(response.context["form"].has_error("membership"))
        
    def test_cannot_correct_inactive_membership(self):

        self.client.login(username="superadmin", password="testpassword123")

        self.journalist_membership.status = "inactive"
        self.journalist_membership.save()

        response = self.client.post(self.url, {
            "membership": self.journalist_membership.pk,
            "field_corrected": "role",
            "new_value": "editor",
            "reason": "Testing inactive membership."
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(AdministrativeCorrection.objects.count(), 0)
        self.assertTrue(response.context["form"].has_error("membership"))
        
    def test_cannot_deactivate_last_active_admin(self):

        self.client.login(username="superadmin", password="testpassword123")

        response = self.client.post(self.url, {
            "membership": self.admin_membership.pk,
            "field_corrected": "status",
            "new_value": "inactive",
            "reason": "Testing last active admin protection."
        })

        self.assertEqual(response.status_code, 200)

        self.admin_membership.refresh_from_db()

        self.assertEqual(self.admin_membership.status, "active")
        self.assertEqual(AdministrativeCorrection.objects.count(), 0)
        
    def test_can_correct_admin_when_another_active_admin_exists(self):

        self.client.login(username="superadmin", password="testpassword123")

        second_admin_user = User.objects.create_user(
            username="secondadmin",
            password="testpassword123"
        )

        second_admin_profile = JournalistProfile.objects.create(user=second_admin_user)

        PublisherMembership.objects.create(
            journalist=second_admin_profile,
            publisher=self.publisher,
            role="admin",
            status="active"
        )

        response = self.client.post(self.url, {
            "membership": self.admin_membership.pk,
            "field_corrected": "role",
            "new_value": "editor",
            "reason": "Correcting administrator role."
        })

        self.assertEqual(response.status_code, 302)

        self.admin_membership.refresh_from_db()

        self.assertEqual(self.admin_membership.role, "editor")
        self.assertEqual(AdministrativeCorrection.objects.count(), 1)
        
    def test_correction_records_membership_references(self):

        self.client.login(username="superadmin", password="testpassword123")

        response = self.client.post(self.url, {
            "membership": self.journalist_membership.pk,
            "field_corrected": "role",
            "new_value": "editor",
            "reason": "Testing audit references."
        })

        self.assertEqual(response.status_code, 302)

        correction = AdministrativeCorrection.objects.get()

        self.assertEqual(correction.membership_reference,
                         f"membership #{self.journalist_membership.pk} - journalist at Test Publisher"
                         )
        
        self.assertEqual(correction.publisher_reference, "Test Publisher")
        self.assertEqual(correction.journalist_reference, "journalist")    

    def test_correction_reason_is_stripped(self):

        self.client.login(username="superadmin", password="testpassword123")

        response = self.client.post(self.url, {
            "membership": self.journalist_membership.pk,
            "field_corrected": "role",
            "new_value": "editor",
            "reason": "   Testing whitespace removal.   "
        })

        self.assertEqual(response.status_code, 302)

        correction = AdministrativeCorrection.objects.get()

        self.assertEqual(correction.reason, "Testing whitespace removal.")
        
    def test_failed_correction_does_not_modify_membership(self):

        self.client.login(username="superadmin", password="testpassword123")

        response = self.client.post(self.url, {
            "membership": self.journalist_membership.pk,
            "field_corrected": "role",
            "new_value": "journalist",
            "reason": "Testing failed correction integrity."
        })

        self.assertEqual(response.status_code, 200)

        self.journalist_membership.refresh_from_db()

        self.assertEqual(self.journalist_membership.role, "journalist")
        self.assertEqual(self.journalist_membership.status, "active")
        self.assertEqual(AdministrativeCorrection.objects.count(), 0)