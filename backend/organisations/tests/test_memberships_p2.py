from django.test import TestCase
from django.contrib.auth.models import User
from django.urls import reverse, resolve
from organisations.models import Publisher, PublisherMembership, MembershipRequest
from users.models import JournalistProfile
from unittest.mock import patch
from django.http import HttpResponse
# Create your tests here.


class ReviewLeaveRequestTests(TestCase):
    
    def setUp(self):
        
        self.admin_user = User.objects.create_user(
            username="admin",
            password="testpass123"
        )
        
        self.admin_profile = JournalistProfile.objects.create(user=self.admin_user)
        
        self.member_user = User.objects.create_user(
            username="member",
            password="testpass123"
        )
        
        self.member_profile = JournalistProfile.objects.create(user=self.member_user)
        
        self.publisher = Publisher.objects.create(name="Daily News") 
        
        self.admin_membership = PublisherMembership.objects.create(
            journalist=self.admin_profile,
            publisher=self.publisher,
            role="admin",
            status="active"
        )
        
        self.member_membership = PublisherMembership.objects.create(
            journalist=self.member_profile,
            publisher=self.publisher,
            role="journalist",
            status="active",
            pending_request="leave"
        )
        
        self.leave_request = MembershipRequest.objects.create(
            membership=self.member_membership,
            journalist=self.member_profile,
            publisher=self.publisher,
            request_type="leave",
            status="pending"
        )
        
        self.url = reverse("organisations:review_leave_request", 
                           kwargs={"pk": self.publisher.pk,
                                   "request_id": self.leave_request.pk})
        
        self.client.login(
            username="admin",
            password="testpass123"
        )
        
    def test_admin_can_approve_leave_request(self):
        
        response = self.client.post(self.url, {"decision": "approve"})
        
        self.member_membership.refresh_from_db()
        self.leave_request.refresh_from_db()
        
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.member_membership.status, "inactive")
        self.assertEqual(self.member_membership.pending_request, "")
        self.assertIsNotNone(self.leave_request.reviewed_at)
        
        self.assertEqual(self.leave_request.status, "approved")
        self.assertIsNotNone(self.leave_request.reviewed_at)
        self.assertEqual(self.leave_request.reviewed_by, self.admin_profile)
        
    def test_admin_can_reject_leave_request(self):
        
        response = self.client.post(self.url, {"decision": "reject"})
        
        self.member_membership.refresh_from_db()
        self.leave_request.refresh_from_db()
        
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.member_membership.status, "active")
        self.assertEqual(self.member_membership.pending_request, "")
        self.assertIsNone(self.member_membership.left_at)
        
        self.assertEqual(self.leave_request.status, "rejected")
        self.assertIsNotNone(self.leave_request.reviewed_at)
        self.assertEqual(self.leave_request.reviewed_by, self.admin_profile)
        
        
    def test_non_admin_cannot_review_leave_request(self):
        
        self.client.logout()
        self.client.login(
            username="member",
            password="testpass123"
        )
        
        response = self.client.post(self.url, {"descision": "approve"})
        
        self.member_membership.refresh_from_db()
        self.leave_request.refresh_from_db()
        
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.member_membership.status, "active")
        self.assertEqual(self.leave_request.status, "pending")
        

    def test_user_without_journalist_profile_cannot_reviews(self):
        
        user = User.objects.create_user(
            
                username="no_profile",
                password="testpass123"
            )
  
        response = self.client.post(self.url, {"decision": "approve"})
        
        self.assertEqual(response.status_code, 302)
        
    def test_invalid_decision_cannot_be_processed(self):
        
        response = self.client.post(self.url, {"decision": "cancel"})
        
        self.member_membership.refresh_from_db()
        self.leave_request.refresh_from_db()
        
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.member_membership.status, "active")
        self.assertEqual(self.leave_request.status, "pending")
        
    def test_already_reviewed_request_cannot_be_reviewed(self):
        
        self.leave_request.status = "approved"
        self.leave_request.save(update_fields=(["status"]))
        
        response = self.client.post(self.url, {"decision": "reject"})
        
        self.leave_request.refresh_from_db()
        
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.leave_request.status, "approved")   
    
    def test_cannot_review_another_publishers_leave_request(self):
        
        other_publisher = Publisher.objects.create( name="Other News")
        
        other_user = User.objects.create_user(
            username="other_member",
            password="testpass123"
        )
        
        other_profile = JournalistProfile.objects.create(user=other_user)
        
        other_membership = PublisherMembership.objects.create(
            journalist=other_profile,
            publisher=other_publisher,
            role="journalist",
            status="active",
            pending_request="leave"
        )
        
        other_request = MembershipRequest.objects.create(
            membership=other_membership,
            journalist=other_profile,
            publisher=other_publisher,
            request_type="leave",
            status="pending"
        )
        
        response = self.client.post(reverse(
            "organisations:review_leave_request", kwargs={"pk": self.publisher.pk, "request_id": other_request.pk},), {"decisions": "approve"})
        
        
        other_membership.refresh_from_db()
        other_request.refresh_from_db()
        
        self.assertEqual(response.status_code, 302)
        self.assertEqual(other_membership.status, "active")
        self.assertEqual(other_request.status, "pending")
          
    def test_invalid_membership_state_cannot_be_reviewed(self):
        
        self.member_membership.pending_request = ""
        self.member_membership.save(update_fields=["pending_request"])
        
        response = self.client.post(self.url, {"decision": "approve"})
        
        self.member_membership.refresh_from_db()
        self.leave_request.refresh_from_db()
        
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.member_membership.status, "active")
        self.assertEqual(self.leave_request.status, "pending")
              
    def test_get_request_is_not_allowed(self):
        
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 405)
        

class MyPublisherMembershipsTests(TestCase):
    
    def setUp(self):
        
        self.user = User.objects.create_user(
            username="journalist", 
            password="testpass123"
        )
        
        self.journalist_profile = JournalistProfile.objects.create(user=self.user)

        self.publisher = Publisher.objects.create(name="Daily News")     
        
        self.membership = PublisherMembership.objects.create(
            journalist=self.journalist_profile,
            publisher=self.publisher,
            role="journalist",
            status="active"
        )
        
    def test_unauthenticated_user_cannot_view_membership(self):
        
        response = self.client.get(reverse("organisations:my_publisher_memberships"))
        
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response.url)
    
    def test_user_user_without_journalist_profile_cannot_view_memberships(self):
        
        user = User.objects.create_user(
            username="no_profile",
            password="testpass123"
        )
        
        self.client.login(
            username="no_profile",
            password="testpass123"
        )
        
        response = self.client.get(reverse("organisations:my_publisher_memberships"))
        
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse("home"))
    
    @patch("organisations.views.render", return_value=HttpResponse()) 
    def test_journalist_can_view_their_memberships(self, mock_render):
        
        self.client.login(
            username="journalist",
            password="testpass123"
        )
        
        response = self.client.get(reverse("organisations:my_publisher_memberships"))
        
        self.assertEqual(response.status_code, 200)
        
        mock_render.assert_called_once()
        
        context = mock_render.call_args[0][2]
        
        self.assertEqual(list(context["memberships"]), [self.membership])
        
        
class MyMembershipRequestsTests(TestCase):
    
    def setUp(self):
        
        self.user = User.objects.create_user(
            username="journalist",
            password="testpass123" 
        )
        
        self.journalist_profile = JournalistProfile.objects.create(
            user=self.user
        )
        
        self.publisher = Publisher.objects.create(name="Daily News")
        
        self.membership = PublisherMembership.objects.create(
            journalist=self.journalist_profile,
            publisher=self.publisher,
            role="journalist",
            status="active"
        )
        
    def test_unathenticated_user_cannot_view_membership_requests(self):
        
        response = self.client.get(reverse(
            "organisations:my_membership_requests"
        ))
        
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response.url)
        
    def test_user_without_journalist_profile_cannot_view_membership_requests(self):
        
        user = User.objects.create_user(
            username="no_profile",
            password="testpass123"
        )
        
        self.client.login(
            username="no_profile",
            password="testpass123"
        )
        
        response = self.client.get(reverse(
            "organisations:my_membership_requests"
        ))
        
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse("home"))
        
    @patch("organisations.views.render", return_value=HttpResponse())
    def test_journalist_can_view_membership_requests(self, mock_render):
        
        self.client.login(
            username="journalist",
            password="testpass123"
        )
        
        response = self.client.get(reverse("organisations:my_membership_requests"))
        
        self.assertEqual(response.status_code, 200)
        mock_render.assert_called_once()
        
    @patch("organisations.views.render", return_value=HttpResponse())
    def test_journalist_only_sees_their_own_requests(self, mock_render):
        
        other_user = User.objects.create_user(
            username="other_journalist",
            password="testpass123" 
        )
        
        other_profile = JournalistProfile.objects.create(user=other_user)
        
        other_publisher = Publisher.objects.create(name="Other News")
        
        other_membership = PublisherMembership.objects.create(
            journalist=other_profile,
            publisher=other_publisher,
            role="journalist",
            status="active"
        )
        
        own_request = MembershipRequest.objects.create(
            membership=self.membership,
            journalist=self.journalist_profile,
            publisher=self.publisher,
            request_type="join",
            status="approved"
        )
        
        other_request = MembershipRequest.objects.create(
            membership=other_membership,
            journalist=other_profile,
            publisher=other_publisher,
            request_type="join",
            status="approved" 
        )
        
        self.client.login(
            username="journalist",
            password="testpass123" 
        )
        
        self.client.get(reverse("organisations:my_membership_requests"))
        
        context = mock_render.call_args[0][2]
        
        self.assertEqual(list(context["membership_requests"]), [own_request])
        self.assertNotIn(other_request, context["membership_requests"])
        
    @patch("organisations.views.render", return_value=HttpResponse())
    def test_membership_requests_are_ordered_newest_first(self, mock_render):
        
        older_request = MembershipRequest.objects.create(
            membership=self.membership,
            journalist=self.journalist_profile,
            publisher=self.publisher,
            request_type="join",
            status="approved"
        )
        
        newer_request = MembershipRequest.objects.create(
            membership=self.membership,
            journalist=self.journalist_profile,
            publisher=self.publisher,
            request_type="leave",
            status="rejected" 
        )
        
        self.client.login(
            username="journalist",
            password="testpass123" 
        )
        
        self.client.get(reverse(
            "organisations:my_membership_requests"
        ))
        
        context = mock_render.call_args[0][2]
        
        self.assertEqual(list(context["membership_requests"]), [newer_request, older_request])
        

class CancelJoinRequestTests(TestCase):
    
    def setUp(self):
        
        self.user = User.objects.create_user(
            username="journalist",
            password="testpass123"
        )
        
        self.journalist_profile = JournalistProfile.objects.create(user=self.user)
        
        self.publisher = Publisher.objects.create(name="Daily News")
        
        self.membership = PublisherMembership.objects.create(
            journalist=self.journalist_profile,
            publisher=self.publisher,
            role="journalist",
            status="pending",
            pending_request="join"
        )
        
        self.membership_request = MembershipRequest.objects.create(
            membership=self.membership,
            journalist=self.journalist_profile,
            publisher=self.publisher,
            request_type="join",
            status="pending"
        )
        
    def test_unathenticated_user_cannot_cancel_join_request(self):
        
        response = self.client.post(reverse(
            "organisations:cancel_join_request",
            kwargs={"request_id": self.membership_request.pk}
        ))
        
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response.url)
        
        self.membership_request.refresh_from_db()
        self.membership.refresh_from_db()
        
        self.assertEqual(self.membership_request.status, "pending")
        self.assertEqual(self.membership.status, "pending")
        
    def test_user_without_journalist_profile_cannot_cancel_join_request(self):
        
        user = User.objects.create_user(
            username="no_profile",
            password="testpass123"
        )
        
        self.client.login(
            username="no_profile",
            password="testpass123"
        )
        
        response = self.client.post(reverse(
            "organisations:cancel_join_request",
            kwargs={"request_id": self.membership_request.pk}
        ))
        
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url,
                         reverse("organisations:my_membership_requests"))
        
        self.membership_request.refresh_from_db()
        self.membership.refresh_from_db()
        
        self.assertEqual(self.membership_request.status, "pending")
        self.assertEqual(self.membership.status, "pending")
        
    def test_journalist_can_cancel_their_own_pending_join_request(self):
        
        self.client.login(
            username="journalist",
            password="testpass123"
        )
        
        response = self.client.post(reverse(
            "organisations:cancel_join_request",
            kwargs={"request_id": self.membership_request.pk}
        ))
        
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url,
                         reverse("organisations:my_membership_requests"))
        
        self.membership_request.refresh_from_db()
        
        self.assertEqual(self.membership_request.status, "cancelled")
        self.assertIsNotNone(self.membership_request.reviewed_at)
        
        self.assertFalse(PublisherMembership.objects.filter(
            pk=self.membership.pk
        ).exists())
        
    def test_journalist_cannot_cancel_another_journalist_join_request(self):
        
        another_user = User.objects.create_user(
            username="another_journalist",
            password="testpass123"
        )
        
        another_profile = JournalistProfile.objects.create(user=another_user)
        
        self.client.login(username="another_journalist", password="testpass123")
        
        response = self.client.post(
            reverse(
                "organisations:cancel_join_request",
                kwargs=dict(request_id=self.membership_request.pk)
            )
        )
            
        self.assertEqual(response.url, 
                         reverse("organisations:my_membership_requests"))
        
        self.membership_request.refresh_from_db()
        self.membership.refresh_from_db()
        
        self.assertEqual(self.membership_request.status, "pending")
        self.assertEqual(self.membership.status, "pending")
        
    def test_journalist_cannot_cancel_non_pending_join_request(self):
        
        self.membership_request.status = "approved"
        self.membership_request.save(update_fields=["status"])
        
        self.client.login(
            username="journalist",
            password="testpass123")
        
        response = self.client.post(reverse(
            "organisations:cancel_join_request",
            kwargs={"request_id": self.membership_request.pk}
        ))
        
        self.assertEqual(response.url, 
                         reverse("organisations:my_membership_requests"))
        
        self.membership_request.refresh_from_db()
        self.membership.refresh_from_db()
        
        self.assertEqual(self.membership_request.status, "approved")
        self.assertEqual(self.membership.status, "pending")
    
    @patch("organisations.views.render", return_value=HttpResponse())   
    def test_journalist_cannot_cancel_request_without_associated_membership(self, mock_render):
        
        self.membership.delete()
        
        self.client.login(
            username="journalist",
            password="testpass123"
        )
        
        response = self.client.post(reverse("organisations:cancel_join_request",
                                            kwargs={"request_id": self.membership_request.pk}))
        
        self.assertEqual(response.url,
                         reverse("organisations:my_membership_requests"))
        
        self.membership_request.refresh_from_db()
        
        self.assertEqual(self.membership_request.status, "pending")
        self.assertIsNone(self.membership_request.membership)
    
    @patch("organisations.views.render", return_value=HttpResponse())  
    def test_journalist_cannot_cancel_request_if_membership_is_not_pending(self, mock_render):
        
        self.membership.status = "active"
        self.membership.save(update_fields=["status"])
        
        self.client.login(
            username="journalist",
            password="testpass123"
        )
        
        response = self.client.post(
            reverse(
                "organisations:cancel_join_request",
                kwargs={"request_id": self.membership_request.pk}
            )
        )
        
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url,
                         reverse("organisations:my_membership_requests"))
        
        self.membership_request.refresh_from_db()
        self.membership.refresh_from_db()
        
        self.assertEqual(self.membership_request.status, "pending")
        self.assertEqual(self.membership.status, "active")
        
    def test_get_request_is_not_allowed(self):
        
        self.client.login(
            username="journalist",
            password="testpass123"
        )
        
        response = self.client.get(reverse(
            "organisations:cancel_join_request",
            kwargs={"request_id": self.membership_request.pk}
        ), follow=False)
        
        self.assertEqual(response.status_code, 405)
        
        self.membership_request.refresh_from_db()
        self.membership.refresh_from_db()
        
        self.assertEqual(self.membership_request.status, "pending")
        self.assertEqual(self.membership.status, "pending")

   
class CancelLeaveRequestTests(TestCase):
    
    def setUp(self):
        
        self.user = User.objects.create_user(
            username="journalist",
            password="testpass123"
        )
        
        self.journalist_profile = JournalistProfile.objects.create(user=self.user)
        
        self.publisher = Publisher.objects.create(name="Daily News")

        self.membership = PublisherMembership.objects.create(
            journalist=self.journalist_profile,
            publisher=self.publisher,
            role="journalist",
            status="active",
            pending_request="leave"
        )
        
        self.membership_request = MembershipRequest.objects.create(
            membership=self.membership,
            journalist=self.journalist_profile,
            publisher=self.publisher,
            request_type="leave",
            status="pending" 
        )
        
    def test_unathenticated_user_cannot_cancel_leave_request(self):
        
        response = self.client.post(reverse(
            "organisations:cancel_leave_request",
            kwargs={"request_id": self.membership_request.pk}
                                            ))
        
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response.url)
        
    def test_user_without_journalist_profile_cannot_cancel_leave_request(self):
        
        user = User.objects.create_user(
            username="no_profile",
            password="testpass123"
        )

        self.client.login(
            username="no_profile",
            password="testpass123"
        )

        response = self.client.post(reverse(
                "organisations:cancel_leave_request",
                kwargs={"request_id": self.membership_request.pk}
            ))

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url,
                         reverse("organisations:my_membership_requests"))

        self.membership_request.refresh_from_db()
        self.membership.refresh_from_db()

        self.assertEqual(self.membership_request.status, "pending")
        self.assertEqual(self.membership.pending_request, "leave")
        
    def test_journalist_can_cancel_own_leave_request(self):
        
        self.client.login(
            username="journalist",
            password="testpass123"
        )

        response = self.client.post(reverse(
            "organisations:cancel_leave_request",
            kwargs={"request_id": self.membership_request.pk}
            ))

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url,
                         reverse("organisations:my_membership_requests"))

        self.membership_request.refresh_from_db()
        self.membership.refresh_from_db()

        self.assertEqual(self.membership_request.status, "cancelled")
        self.assertIsNotNone(self.membership_request.reviewed_at)
        self.assertEqual(self.membership.status, "active")
        self.assertEqual(self.membership.pending_request, "")
        
    def test_journalist_cannot_cancel_another_journalist_leave_requeest(self):
        
        another_user = User.objects.create_user(
            username="another_journalist",
            password="testpass123"
        )
        
        login_successful = self.client.login(
            username="journalist",
            password="testpass123"
        )
        
        self.assertTrue(login_successful)
        
        another_profile = JournalistProfile.objects.create(user=another_user)
        
        another_membership = PublisherMembership.objects.create(
            journalist=another_profile,
            publisher=self.publisher,
            role="journalist",
            status="active",
            pending_request="leave"
        )
        
        another_request = MembershipRequest.objects.create(
            membership=another_membership,
            journalist=another_profile,
            publisher=self.publisher,
            request_type="leave",
            status="pending"
        )
        
        response = self.client.post(reverse(
            "organisations:cancel_leave_request",
            kwargs={"request_id": another_request.pk}
        ))
        
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url,
                         reverse("organisations:my_membership_requests"))
        
        another_request.refresh_from_db()
        another_membership.refresh_from_db()
        
        self.assertEqual(another_request.status, "pending")
        self.assertEqual(another_membership.pending_request, "leave")
        
    def test_journalist_cannot_canecel_non_pending_leave_request(self):
        
        self.membership_request.status = "approved"
        self.membership_request.save(update_fields=["status"])

        self.client.login(
            username="journalist",
            password="testpass123"
        )
        
        login_successful = self.client.login(
            username="journalist",
            password="testpass123"
        )
                
        self.assertTrue(login_successful)
        
        response = self.client.post(reverse(
            "organisations:cancel_leave_request",
            kwargs={"request_id": self.membership_request.pk}
            ))
        
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url,
                         reverse("organisations:my_membership_requests"))
        
        self.membership_request.refresh_from_db()
        self.membership.refresh_from_db()
        
        self.assertEqual(self.membership_request.status, "approved")
        self.assertEqual(self.membership.pending_request, "leave")
        
    def test_journalist_cannot_leave_request_if_membership_is_inactive(self):
        
        self.membership.status = "inactive"
        self.membership.save(update_fields=["status"])
        
        self.assertTrue(self.client.login(
            username="journalist",
            password="testpass123"
        ))
        
        response = self.client.post(reverse(
            "organisations:cancel_leave_request",
            kwargs={"request_id": self.membership_request.pk}))
        
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url,
                         reverse("organisations:my_membership_requests"))
        
        self.membership_request.refresh_from_db()
        self.membership.refresh_from_db()
        
        self.assertEqual(self.membership_request.status, "pending")
        self.assertEqual(self.membership.status, "inactive")
        self.assertEqual(self.membership.pending_request, "leave")
        
    def test_journalist_cannot_cancel_if_membrship_is_not_awaiting_leave(self):
        
        self.membership.pending_request = ""
        self.membership.save(update_fields=["pending_request"])
        
        self.assertTrue(self.client.login(
            username="journalist",
            password="testpass123"
        ))
        
        response = self.client.post(reverse(
            "organisations:cancel_leave_request",
            kwargs={"request_id": self.membership_request.pk}
        ))
        
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url,
                         reverse("organisations:my_membership_requests"))
        
        self.membership_request.refresh_from_db()
        self.membership.refresh_from_db()
        
        self.assertEqual(self.membership_request.status, "pending")
        self.assertEqual(self.membership.status, "active")
        self.assertEqual(self.membership.pending_request, "")
        
    def test_journalist_cannot_cancel_another_journalist_leave_request(self):
        
        another_user = User.objects.create_user(
            username="another_journalist",
            password="testpass123"
        )
        
        another_profile = JournalistProfile.objects.create(user=another_user)
        
        another_membership = PublisherMembership.objects.create(
            journalist=another_profile,
            publisher=self.publisher,
            role="journalist",
            status="active",
            pending_request="leave"
        )
        
        another_request = MembershipRequest.objects.create(
            membership=another_membership,
            journalist=another_profile,
            publisher=self.publisher,
            request_type="leave",
            status="pending" 
        )
        
        self.assertTrue(self.client.login(
            username="journalist",
            password="testpass123"
        ))
        
        response = self.client.post(reverse(
            "organisations:cancel_leave_request",
            kwargs={"request_id": another_request.pk}
        ))
        
        self.assertEqual(response.status_code, 302)
        
        another_request.refresh_from_db()
        another_membership.refresh_from_db()
        
        self.assertEqual(another_request.status, "pending")
        self.assertEqual(another_membership.status, "active")
        self.assertEqual(another_membership.pending_request, "leave")
        
    def test_journalist_cannot_cancel_non_pending_leave_request(self):
        
        self.membership_request.status = "approved"
        self.membership_request.save(update_fields=["status"])
        
        self.assertTrue(self.client.login(
            username="journalist",
            password="testpass123"
        ))
        
        response = self.client.post(reverse(
            "organisations:cancel_leave_request", 
            kwargs={"request_id": self.membership_request.pk}
        ))
        
        self.membership_request.status
    
    def test_get_request_is_not_allowed(self):
            
        self.assertTrue(self.client.login(
            username="journalist",
            password="testpass123"
        ))
        
        response = self.client.get(reverse(
            "organisations:cancel_leave_request",
            kwargs={"request_id": self.membership_request.pk}
            ))
        
        self.assertEqual(response.status_code, 405)

        
class RemoveMemberTests(TestCase):
    
    def setUp(self):
        
        self.admin_user = User.objects.create_user(
            username="admin",
            password="testpass123"
        )
        
        self.admin_profile = JournalistProfile.objects.create(
            user=self.admin_user
        )
        
        self.member_user = User.objects.create_user(
            username="member",
            password="testpass123"
        )
        
        self.member_profile = JournalistProfile.objects.create(
            user=self.member_user
        )
        
        self.publisher = Publisher.objects.create(name="Test Publisher")
        
        self.admin_membership = PublisherMembership.objects.create(
            journalist=self.admin_profile,
            publisher=self.publisher,
            role="admin",
            status="active"
        )
        
        self.member_membership = PublisherMembership.objects.create(
            journalist=self.member_profile,
            publisher=self.publisher,
            role="journalist",
            status="active"
        )
        
        self.url = reverse(
            "organisations:remove_member",
            kwargs={"pk": self.publisher.pk,
                    "membership_id": self.member_membership.pk
                    })
        
    def test_admin_can_remove_active_member(self):
            
        self.client.force_login(self.admin_user)

        response = self.client.post(self.url)

        self.member_membership.refresh_from_db()

        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            response.url,
            reverse(
                "organisations:publisher_members",
                kwargs={"pk": self.publisher.pk}
            )
        )
                
        self.assertEqual(self.member_membership.status, "inactive")
        self.assertIsNotNone(self.member_membership.left_at)
        self.assertEqual(self.member_membership.pending_request, "join")

    def test_admin_can_remove_another_admin_if_another_admin_exists(self):
        
        another_admin_user = User.objects.create_user(
            username="another_admin",
            password="testpass123"
        )
        
        another_admin_profile = JournalistProfile.objects.create(
            user=another_admin_user
        )

        another_admin_membership = PublisherMembership.objects.create(
            journalist=another_admin_profile,
            publisher=self.publisher,
            role="admin",
            status="active"
        )

        self.client.force_login(self.admin_user)

        url = reverse(
            "organisations:remove_member",
            kwargs={"pk": self.publisher.pk,
                    "membership_id": another_admin_membership.pk})

        response = self.client.post(url)

        another_admin_membership.refresh_from_db()

        self.assertRedirects(response,
                             reverse("organisations:publisher_members",
                                     kwargs={"pk": self.publisher.pk}
                                     ))
        
        self.assertEqual(another_admin_membership.status, "inactive")

    def test_admin_cannot_remove_last_active_admin(self):
        
        self.client.force_login(self.admin_user)

        url = reverse(
            "organisations:remove_member",
            kwargs={
                "pk": self.publisher.pk,
                "membership_id": self.admin_membership.pk
            }
        )

        response = self.client.post(url)

        self.admin_membership.refresh_from_db()

        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            response.url,
            reverse(
                "organisations:publisher_members",
                kwargs={"pk": self.publisher.pk}
                    )
                )
        
        self.assertEqual(self.admin_membership.status, "active")
        self.assertIsNone(self.admin_membership.left_at)
        
    def test_non_admin_cannot_remove_member(self):
        
        non_admin_user = User.objects.create_user(
            username="non_admin",
            password="testpass123"
        )
        
        non_admin_profile = JournalistProfile.objects.create(user=non_admin_user)

        PublisherMembership.objects.create(
            journalist=non_admin_profile,
            publisher=self.publisher,
            role="journalist",
            status="active"
        )

        self.client.force_login(non_admin_user)

        response = self.client.post(self.url)

        self.member_membership.refresh_from_db()

        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            response.url,
            reverse(
                "organisations:publisher_members",
                kwargs={"pk": self.publisher.pk}
                )
            )
        
        self.assertEqual(self.member_membership.status, "active")
        
    def test_user_without_journalist_profile_cannot_remove_member(self):
        
        user_without_profile = User.objects.create_user(
            username="no_profile",
            password="testpass123"
        )

        self.client.force_login(user_without_profile)

        response = self.client.post(self.url)

        self.member_membership.refresh_from_db()

        self.assertEqual(
            response.status_code, 302
        )
        self.assertEqual(
            response.url,
            reverse(
                "organisations:publisher_detail",
                kwargs={"pk": self.publisher.pk}
            )
        )
                
        self.assertEqual(self.member_membership.status, "active")
        
    def test_admin_cannot_remove_membership_from_another_publisher(self):
        
        other_publisher = Publisher.objects.create(name="Other Publisher")

        other_user = User.objects.create_user(
            username="other_member",
            password="testpass123"
        )
        
        other_profile = JournalistProfile.objects.create(user=other_user)

        other_membership = PublisherMembership.objects.create(
            journalist=other_profile,
            publisher=other_publisher,
            role="journalist",
            status="active"
        )

        self.client.force_login(self.admin_user)

        url = reverse("organisations:remove_member", kwargs={
                "pk": self.publisher.pk,
                "membership_id": other_membership.pk
            }
        )

        response = self.client.post(url)

        other_membership.refresh_from_db()

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse(
                "organisations:publisher_members",
                kwargs={"pk": self.publisher.pk}
            )
        )

        self.assertEqual(other_membership.status, "active")
        
    def test_admin_cannot_remove_nonexistent_membership(self):
        
        self.client.force_login(self.admin_user)

        url = reverse("organisations:remove_member", kwargs={
                "pk": self.publisher.pk,
                "membership_id": 99999
            }
        )

        response = self.client.post(url)

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url,
                         reverse("organisations:publisher_members", 
                                 kwargs={"pk": self.publisher.pk})
                         )

    def test_get_request_is_not_allowed(self):
        
        self.client.force_login(self.admin_user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 405)
        
