from django.test import TestCase
from django.contrib.auth.models import User
from django.urls import reverse, resolve
from organisations.models import Publisher, PublisherMembership, AdministrativeCorrection, AdministrativeCorrectionReversal
from users.models import JournalistProfile
from django.http import HttpResponse
from django.contrib.messages import get_messages

# Create your tests here.


class ReverseAdministrativeCorrectionTests(TestCase):
    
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
            role="editor",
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
       
        self.url = reverse(
                "organisations:reverse_administrative_correction",
                kwargs={"pk": self.correction.pk}
            )
        
    def test_anonymous_user_is_redirected_to_login(self):

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 302)
        self.assertIn("login", response.url)
          
    def test_non_superuser_cannot_reverse_correction(self):

        self.client.login(
            username="publisheradmin",
            password="testpassword123"
        )

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 302)
        self.assertIn("login", response.url)
    
    def test_non_superuser_cannot_reverse_correction(self):

        self.client.login(
            username="publisheradmin",
            password="testpassword123"
        )

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 302)
        self.assertIn("login", response.url) 

    def test_reversal_page_displays_correct_correction(self):

        self.client.login(
            username="superadmin",
            password="testpassword123"
        )

        response = self.client.get(self.url)

        self.assertEqual(
            response.context["correction"],
            self.correction
        )
        
    def test_successful_reversal_restores_previous_value(self):

        self.client.login(
            username="superadmin",
            password="testpassword123"
        )

        response = self.client.post(
            self.url,
            {"reason": "Correcting an incorrectly assigned role."}
        )

        self.journalist_membership.refresh_from_db()

        self.assertEqual(
            self.journalist_membership.role,
            "journalist"
        )

        self.assertRedirects(
            response,
            reverse(
                "organisations:administrative_correction_detail",
                kwargs={"pk": self.correction.pk}
            )
        )
    
    def test_successful_reversal_creates_audit_record(self):

        self.client.login(
            username="superadmin",
            password="testpassword123"
        )

        self.client.post(
            self.url,
            {"reason": "Correcting an incorrectly assigned role."}
        )

        reversal = AdministrativeCorrectionReversal.objects.get(
            original_correction=self.correction
        )

        self.assertEqual(reversal.previous_value, "editor")
        self.assertEqual(reversal.restored_value, "journalist")
        self.assertEqual(reversal.reason, "Correcting an incorrectly assigned role.")
        self.assertEqual(reversal.reversed_by, self.superuser)
        self.assertEqual(reversal.membership, self.journalist_membership)
        
    def test_correction_cannot_be_reversed_twice(self):

        self.client.login(
            username="superadmin",
            password="testpassword123"
        )

        self.client.post(
            self.url,
            {"reason": "First reversal."}
        )
        
        first_response = self.client.post(
            self.url,
            {"reason": "First reversal."}
        )
        
        print("FIRST RESPONSE CONTENT:", first_response.content.decode())

        print("FIRST RESPONSE CONTEXT:", first_response.context)

        print("FIRST STATUS:", first_response.status_code)
        print("FIRST URL:", first_response.url if first_response.status_code == 302 else "No redirect")

        print(
            "REVERSAL COUNT:",
            AdministrativeCorrectionReversal.objects.filter(
                original_correction=self.correction
            ).count()
        )

        response = self.client.post(
            self.url,
            {"reason": "Second reversal."}
        )
        
        print("SECOND STATUS:", response.status_code)
        print("SECOND FORM ERRORS:", response.context["form"].errors)
        print("SECOND NON-FIELD ERRORS:", response.context["form"].non_field_errors())
        print("SECOND REVERSAL COUNT:",
              AdministrativeCorrectionReversal.objects.filter(
                original_correction=self.correction
                ).count()
              )

        self.assertEqual(response.status_code, 200)

        self.assertContains(
            response,
            "This correction has already been reversed"
        )

        self.assertEqual(
            AdministrativeCorrectionReversal.objects.filter(
                original_correction=self.correction
            ).count(),
            1
        )