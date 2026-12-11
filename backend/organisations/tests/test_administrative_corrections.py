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
        
    def create_correction(
        self,
        membership=None,
        field_corrected="role",
        previous_value="journalist",
        new_value="editor",
        reason="Testing administrative correction.",
        corrected_by=None
    ):
        membership = membership or self.journalist_membership
        corrected_by = corrected_by or self.superuser

        return AdministrativeCorrection.objects.create(
            membership=membership,
            membership_reference=(
                f"membership #{membership.pk} - "
                f"{membership.journalist.user.username} at {membership.publisher.name}"
            ),
            publisher_reference=membership.publisher.name,
            journalist_reference=membership.journalist.user.username,
            field_corrected=field_corrected,
            previous_value=previous_value,
            new_value=new_value,
            reason=reason,
            corrected_by=corrected_by
        )
    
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
        
    def create_correction(
        self,
        membership=None,
        field_corrected="role",
        previous_value="journalist",
        new_value="editor",
        reason="Testing administrative correction.",
        corrected_by=None
    ):
        if membership is None:
            membership = self.journalist_membership

        if corrected_by is None:
            corrected_by = self.superuser

        return AdministrativeCorrection.objects.create(
            membership=membership,
            membership_reference=(
                f"membership #{membership.pk} - "
                f"{membership.journalist.user.username} "
                f"at {membership.publisher.name}"
            ),
            publisher_reference=membership.publisher.name,
            journalist_reference=membership.journalist.user.username,
            field_corrected=field_corrected,
            previous_value=previous_value,
            new_value=new_value,
            reason=reason,
            corrected_by=corrected_by
        )
        
    def test_anonymous_user_is_redirected_to_login(self):
        
        response = self.client.get(self.url)
        
        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            response.url,
            "/accounts/login/?next=/organisations/administrative-corrections/"
        )
        
    def test_non_superuser_cannnot_access_history(self):
        
        self.client.login(username="publisheradmin", password="testpassword123")
        
        response = self.client.get(self.url)
        
        self.assertEqual(response.status_code, 302)
        self.assertIn("accounts/login", response.url)
        self.client.login(username="superadmin", password="testpassword123")
    
    def test_superuser_can_access_history(self):

        self.client.login(username="superadmin", password="testpassword123")

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertIn("corrections", response.context)
        
    def test_empty_history_displays_correctly(self):

        self.client.login(username="superadmin", password="testpassword123")

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["corrections"].count(), 0)
        
    def test_all_corrections_are_displayed(self):

        self.create_correction()
        self.create_correction(
            field_corrected="status",
            previous_value="active",
            new_value="pending"
        )

        self.client.login(username="superadmin", password="testpassword123")

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["corrections"].count(), 2)
    
    def test_search_by_membership_reference(self):

        correction = self.create_correction()

        self.client.login(
            username="superadmin",
            password="testpassword123"
        )

        response = self.client.get(self.url, {
            "search": f"membership #{correction.membership.pk}"
        })

        self.assertEqual(response.context["corrections"].count(), 1)
        
    def test_search_by_journalist_username(self):

        self.create_correction()

        self.client.login(
            username="superadmin",
            password="testpassword123"
        )

        response = self.client.get(self.url, {"search": "journalist"})

        self.assertEqual(response.context["corrections"].count(), 1)    

    def test_search_by_reason(self):

        self.create_correction(reason="Investigating an incorrect role.")

        self.client.login(username="superadmin", password="testpassword123")

        response = self.client.get(self.url, {"search": "incorrect role"})

        self.assertEqual(response.context["corrections"].count(), 1)
        
    def test_filter_by_field_corrected(self):

        self.create_correction(field_corrected="role")
        self.create_correction(
            field_corrected="status",
            previous_value="active",
            new_value="pending"
        )

        self.client.login(username="superadmin", password="testpassword123")

        response = self.client.get(self.url, {"field_corrected": "status"})

        self.assertEqual(response.context["corrections"].count(), 1)
        self.assertEqual(response.context["corrections"].first().field_corrected, "status")
        
    def test_filter_by_publisher(self):

        self.create_correction()

        self.client.login(username="superadmin", password="testpassword123")

        response = self.client.get(self.url, {"publisher": "Test Publisher"})

        self.assertEqual(response.context["corrections"].count(), 1)
        
    def test_filter_by_journalist(self):

        self.create_correction()

        self.client.login(username="superadmin", password="testpassword123")

        response = self.client.get(self.url, {"journalist": "journalist"})

        self.assertEqual(response.context["corrections"].count(), 1)
    
    def test_filter_by_corrected_by(self):

        self.create_correction()

        self.client.login(username="superadmin", password="testpassword123")

        response = self.client.get(self.url, {
            "corrected_by": self.superuser.pk
        })

        self.assertEqual(response.context["corrections"].count(), 1)
        
    def test_filter_by_end_date(self):

        correction = self.create_correction()

        self.client.login(username="superadmin", password="testpassword123")

        response = self.client.get(self.url, {
            "date_to": correction.created_at.date().isoformat()
        })

        self.assertEqual(response.context["corrections"].count(), 1)
        
    
class AdministrativeCorrectionReversalHistoryTests(TestCase):
    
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
        
        self.correction = AdministrativeCorrection.objects.create(
            membership=self.journalist_membership,
            membership_reference=(
                f"membership #{self.journalist_membership.pk} - "
                f"{self.journalist_user.username} "
                f"at {self.publisher.name}"
            ),
            publisher_reference=self.publisher.name,
            journalist_reference=self.journalist_user.username,
            field_corrected="role",
            previous_value="journalist",
            new_value="editor",
            reason="Testing administrative correction.",
            corrected_by=self.superuser
        )
        
        self.url = reverse(
            "organisations:administrative_correction_detail",
            kwargs={"pk": self.correction.pk}
        )
        
    def test_anonymous_user_is_redirected_to_login(self):

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 302)
        self.assertIn("login", response.url)

    def test_non_superuser_cannot_access_detail(self):

        self.client.login(
            username="publisheradmin",
            password="testpassword123"
        )

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 302)
        self.assertIn("login", response.url)
        
    def test_superuser_can_access_detail(self):

        self.client.login(
            username="superadmin",
            password="testpassword123"
        )

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        
    def test_correct_correction_is_displayed(self):

        self.client.login(
            username="superadmin",
            password="testpassword123"
        )

        response = self.client.get(self.url)

        self.assertEqual(
            response.context["correction"],
            self.correction
        )
        
    def test_nonexistent_correction_returns_404(self):

        self.client.login(
            username="superadmin",
            password="testpassword123"
        )

        url = reverse(
            "organisations:administrative_correction_detail",
            kwargs={"pk": 99999}
        )

        response = self.client.get(url)

        self.assertEqual(response.status_code, 404)
        

class administrativeCorrectionReversalHistoryTests(TestCase):
    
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
        
        self.correction = AdministrativeCorrection.objects.create(
            membership=self.journalist_membership,
            membership_reference="journalist at Test Publisher",
            publisher_reference=self.publisher.name,
            journalist_reference=self.journalist_user.username,
            field_corrected="role",
            previous_value="journalist",
            new_value="editor",
            reason="Testing administrative correction.",
            corrected_by=self.superuser
        )
        
        self.reversal = AdministrativeCorrectionReversal.objects.create(
            original_correction=self.correction,
            membership=self.journalist_membership,
            membership_reference="journalist at Test Publisher",
            publisher_reference=self.publisher.name,
            journalist_reference=self.journalist_user.username,
            field_corrected="role",
            previous_value="editor",
            restored_value="journalist",
            reason="Testing administrative correction reversal.",
            reversed_by=self.superuser
        )
        
        self.url = reverse(
            "organisations:administrative_correction_reversal_history"
        )

    def test_anonymous_user_is_redirected_to_login(self):

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 302)
        self.assertIn("login", response.url)
    
    def test_non_superuser_cannot_access_reversal_history(self):

        self.client.login(
            username="publisheradmin",
            password="testpassword123"
        )

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 302)
        self.assertIn("login", response.url)
        
    def test_superuser_can_access_reversal_history(self):

        self.client.login(
            username="superadmin",
            password="testpassword123"
        )

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        
    def test_reversal_records_are_displayed(self):

        self.client.login(
            username="superadmin",
            password="testpassword123"
        )

        response = self.client.get(self.url)

        self.assertIn(self.reversal, response.context["reversals"])
        
    def test_search_filters_reversals(self):

        self.client.login(
            username="superadmin",
            password="testpassword123"
        )

        search_terms = [
            "journalist at Test Publisher",
            "Test Publisher",
            "journalist",
            "Testing administrative correction reversal."
        ]

        for term in search_terms:

            response = self.client.get(
                self.url,
                {"search": term}
            )

            self.assertEqual(response.status_code, 200)
            self.assertIn(self.reversal, response.context["reversals"])
            
    def test_filter_by_original_correction(self):

        self.client.login(
            username="superadmin",
            password="testpassword123"
        )

        response = self.client.get(
            self.url,
            {"original_correction": self.correction.pk}
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(self.reversal, response.context["reversals"])
        
    def test_filter_by_reversed_by(self):

        self.client.login(
            username="superadmin",
            password="testpassword123"
        )

        response = self.client.get(
            self.url,
            {"reversed_by": self.superuser.pk}
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(self.reversal, response.context["reversals"])
        
    def test_filter_by_date_range(self):

        self.client.login(
            username="superadmin",
            password="testpassword123"
        )

        reversal_date = self.reversal.created_at.date()

        response = self.client.get(
            self.url,
            {
                "date_from": reversal_date.isoformat(),
                "date_to": reversal_date.isoformat()
            }
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(self.reversal, response.context["reversals"])
        
    def test_invalid_start_date_returns_error(self):

        self.client.login(
            username="superadmin",
            password="testpassword123"
        )

        response = self.client.get(
            self.url,
            {"date_from": "invalid-date"}
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.context["date_error"],
            "invalid start date"
        )
        
    def test_invalid_end_date_returns_error(self):

        self.client.login(
            username="superadmin",
            password="testpassword123"
        )

        response = self.client.get(
            self.url,
            {"date_to": "invalid-date"}
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.context["date_error"],
            "Invalid end date"
        )
        
    def test_start_date_cannot_be_later_than_end_date(self):

        self.client.login(
            username="superadmin",
            password="testpassword123"
        )

        response = self.client.get(
            self.url,
            {
                "date_from": "2026-12-10",
                "date_to": "2026-12-01"
            }
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.context["date_error"],
            "The start date cannot be later than the end date."
        )