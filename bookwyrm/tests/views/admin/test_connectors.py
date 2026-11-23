"""test for app action functionality"""

from unittest.mock import patch

import pytest
from django.contrib.auth.models import Group
from django.contrib.messages.storage.cookie import CookieStorage
from django.template.response import TemplateResponse
from django.test import Client, TestCase
from django.test.client import RequestFactory
from django.urls import reverse

from bookwyrm import models, views
from bookwyrm.connectors import connector_manager
from bookwyrm.management.commands import initdb
from bookwyrm.tests.validate_html import validate_html


class ConnectorViews(TestCase):
    """every response to a get request, html or json"""

    @classmethod
    def setUpTestData(cls):
        """we need basic test data and mocks"""
        with (
            patch("bookwyrm.suggested_users.rerank_suggestions_task.delay"),
            patch("bookwyrm.activitystreams.populate_stream_task.delay"),
            patch("bookwyrm.lists_stream.populate_lists_task.delay"),
        ):
            cls.local_user = models.User.objects.create_user(
                "mouse@local.com",
                "mouse@mouse.mouse",
                "password",
                local=True,
                localname="mouse",
            )
        initdb.init_groups()
        initdb.init_permissions()
        group = Group.objects.get(name="admin")
        cls.local_user.groups.set([group])
        models.SiteSettings.objects.create()

        cls.connector = models.Connector.objects.create(
            identifier="bookwyrm.social",
            name="Bookwyrm.social",
            connector_file="bookwyrm_connector",
            base_url="https://bookwyrm.social",
            books_url="https://bookwyrm.social/book",
            covers_url="https://bookwyrm.social/images/",
            search_url="https://bookwyrm.social/search?q=",
            isbn_search_url="https://bookwyrm.social/isbn/",
            priority=2,
        )

    def setUp(self):
        """individual test setup"""
        self.factory = RequestFactory()

    def test_connector_get(self):
        """there are so many views, this just makes sure it LOADS"""
        view = views.ConnectorSettings.as_view()
        request = self.factory.get("")
        request.user = self.local_user

        result = view(request)
        self.assertIsInstance(result, TemplateResponse)
        validate_html(result.render())
        self.assertEqual(result.status_code, 200)

    def test_deactivate_connector(self):
        """test deactivating a connector"""

        view = views.deactivate_connector

        request = self.factory.post("")
        request.user = self.local_user

        self.assertTrue(self.connector.active)

        view(request, self.connector.id)
        self.connector.refresh_from_db()

        self.assertFalse(self.connector.active)

    def test_activate_connector(self):
        """test activating a connector"""

        view = views.activate_connector

        request = self.factory.post("")
        request.user = self.local_user

        self.connector.active = False
        self.connector.save()

        view(request, self.connector.id)
        self.connector.refresh_from_db()

        self.assertTrue(self.connector.active)

    def test_set_connector_priority(self):
        """test setting connector priority"""

        view = views.set_connector_priority

        request = self.factory.post("", {"priority": "99"})
        request.user = self.local_user

        self.assertEqual(self.connector.priority, 2)

        view(request, self.connector.id)
        self.connector.refresh_from_db()

        self.assertTrue(self.connector.priority, 99)

    pytest.mark.skip("not in use so can't be tested")

    def test_update_connector(self):
        """test updating connector"""

    def test_create_connector(self):
        """test creating a connector"""

        self.assertFalse(
            models.Connector.objects.filter(connector_file="finna").exists()
        )

        view = views.create_connector

        request = self.factory.post("", {"connector_file": "finna"})
        request.user = self.local_user

        view(request)

        self.assertTrue(
            models.Connector.objects.filter(connector_file="finna").exists()
        )

    def test_create_libris_connector(self):
        """test creating a libris connector"""

        self.assertFalse(
            models.Connector.objects.filter(connector_file="libris").exists()
        )

        view = views.create_connector
        request = self.factory.post("", {"connector_file": "libris"})
        request.user = self.local_user
        view(request)

        self.assertTrue(
            models.Connector.objects.filter(connector_file="libris").exists()
        )

    def make_connector(self, identifier, **fields):
        """Create an external connector alongside the BookWyrm fixture."""
        return models.Connector.objects.create(
            identifier=identifier,
            connector_file="openlibrary",
            base_url=f"https://{identifier}",
            books_url=f"https://{identifier}/books",
            covers_url=f"https://{identifier}/covers",
            **fields,
        )

    def bulk_request(self, action, ids):
        """Call the settings view directly for focused batch tests."""
        request = self.factory.post(
            reverse("settings-connectors"), {"action": action, "connector_ids": ids}
        )
        request.user = self.local_user
        request._messages = CookieStorage(request)
        return views.ConnectorSettings.as_view()(request)

    def test_bulk_activate(self):
        """Activate both kinds of connector and clear prior reasons."""
        external = self.make_connector("external.example", priority=7, api_key="key")
        for connector in (self.connector, external):
            connector.deactivate(reason="manual")

        with self.captureOnCommitCallbacks(execute=True):
            response = self.bulk_request(
                "activate", [self.connector.pk, external.pk, external.pk]
            )

        self.assertEqual(response.status_code, 302)
        for connector in (self.connector, external):
            connector.refresh_from_db()
            self.assertTrue(connector.active)
            self.assertIsNone(connector.deactivation_reason)
        self.assertEqual(external.priority, 7)
        self.assertEqual(external.api_key, "key")

    def test_bulk_deactivate(self):
        """Set the manual reason on the entire selection only."""
        external = self.make_connector("external.example", priority=7)
        external.deactivate(reason="domain_block")
        untouched = self.make_connector("untouched.example")
        untouched.deactivate(reason="domain_block")

        response = self.bulk_request("deactivate", [self.connector.pk, external.pk])

        self.assertEqual(response.status_code, 302)
        for connector in (self.connector, external):
            connector.refresh_from_db()
            self.assertFalse(connector.active)
            self.assertEqual(connector.deactivation_reason, "manual")
        untouched.refresh_from_db()
        self.assertFalse(untouched.active)
        self.assertEqual(untouched.deactivation_reason, "domain_block")
        self.assertEqual(external.priority, 7)

    def test_bulk_invalid_input(self):
        """Reject invalid batches, including a valid ID mixed with bad input."""
        cases = (
            ("deactivate", []),
            ("toggle", [self.connector.pk]),
            (["activate", "deactivate"], [self.connector.pk]),
            (["deactivate", "deactivate"], [self.connector.pk]),
            ("deactivate", [self.connector.pk, "bad"]),
            ("deactivate", [self.connector.pk, 0]),
            ("deactivate", [self.connector.pk, 2**64]),
            ("deactivate", [self.connector.pk, self.connector.pk + 1000]),
            ("deactivate", [self.connector.pk] * 501),
        )
        for action, ids in cases:
            with self.subTest(action=action, size=len(ids)):
                result = self.bulk_request(action, ids)
                self.assertEqual(result.status_code, 400)
                self.assertTrue(result.context_data["bulk_error"])
                self.connector.refresh_from_db()
                self.assertTrue(self.connector.active)

    def test_bulk_rolls_back_on_failure(self):
        """A later failure undoes an earlier saved connector update."""
        external = self.make_connector("external.example")
        deactivate = models.Connector.deactivate

        def fail_on_second(connector, reason=None):
            if connector.pk == external.pk:
                raise RuntimeError("simulated write failure")
            deactivate(connector, reason=reason)

        with patch.object(models.Connector, "deactivate", autospec=True) as mutation:
            mutation.side_effect = fail_on_second
            with self.assertRaisesMessage(RuntimeError, "simulated write failure"):
                self.bulk_request("deactivate", [external.pk, self.connector.pk])
            self.assertEqual(mutation.call_count, 2)

        for connector in (self.connector, external):
            connector.refresh_from_db()
            self.assertTrue(connector.active)
            self.assertIsNone(connector.deactivation_reason)

    def test_bulk_form_and_csrf(self):
        """Render the form through the real URL and submit with its CSRF token."""
        external = self.make_connector("external.example")
        self.client = Client(enforce_csrf_checks=True)
        self.client.force_login(self.local_user)
        url = reverse("settings-connectors")
        data = {
            "action": "deactivate",
            "connector_ids": [self.connector.pk, external.pk],
        }

        page = self.client.get(url, data)
        self.assertEqual(page.status_code, 200)
        validate_html(page)
        self.assertContains(page, 'id="bulk-connector-form"')
        self.assertContains(page, 'form="bulk-connector-form"', count=2)
        self.assertContains(page, 'value="activate"')
        self.assertContains(page, 'value="deactivate"')
        self.assertContains(page, "Select external.example")
        self.assertContains(page, '<span class="tag">Active</span>', html=True, count=2)
        self.connector.refresh_from_db()
        self.assertTrue(self.connector.active)

        self.assertEqual(self.client.post(url, data).status_code, 403)
        self.connector.refresh_from_db()
        self.assertTrue(self.connector.active)

        data["csrfmiddlewaretoken"] = self.client.cookies["csrftoken"].value
        response = self.client.post(url, data, follow=True)
        self.assertRedirects(response, url)
        self.assertContains(response, "Processed 2 connectors.")
        self.assertContains(
            response, '<span class="tag">Inactive</span>', html=True, count=2
        )
        self.assertEqual(list(connector_manager.get_connectors()), [])
        for connector in (self.connector, external):
            connector.refresh_from_db()
            self.assertFalse(connector.active)
            self.assertEqual(connector.deactivation_reason, "manual")

        data["action"] = "activate"
        response = self.client.post(url, data, follow=True)
        self.assertRedirects(response, url)
        self.assertContains(
            response, '<span class="tag">Active</span>', html=True, count=2
        )
        self.assertCountEqual(
            (connector.identifier for connector in connector_manager.get_connectors()),
            (self.connector.identifier, external.identifier),
        )
        for connector in (self.connector, external):
            connector.refresh_from_db()
            self.assertTrue(connector.active)
            self.assertIsNone(connector.deactivation_reason)

    def test_bulk_stale_selection_keeps_remaining_checkboxes_checked(self):
        """A disappeared connector leaves the remaining choices ready to retry."""
        external = self.make_connector("external.example")
        self.client.force_login(self.local_user)
        url = reverse("settings-connectors")
        data = {
            "action": "deactivate",
            "connector_ids": [external.pk, external.pk + 1000],
        }
        update_connectors = models.Connector.objects.filter(pk=external.pk)
        with patch.object(
            models.Connector.objects, "none", return_value=update_connectors
        ):
            response = self.client.post(url, data)
        self.assertContains(response, "should be updated", status_code=400)
        self.assertContains(
            response, "The connector selection is no longer valid.", status_code=400
        )
        for connector, checked in ((self.connector, ""), (external, " checked")):
            self.assertContains(
                response,
                f'<input type="checkbox" form="bulk-connector-form" '
                f'name="connector_ids" value="{connector.pk}"{checked}>',
                html=True,
                status_code=400,
            )
            connector.refresh_from_db()
            self.assertTrue(connector.active)

    def test_bulk_post_requires_instance_settings_permission(self):
        """Anonymous and unauthorized sessions cannot mutate connectors."""
        url = reverse("settings-connectors")
        data = {"action": "deactivate", "connector_ids": [self.connector.pk]}
        response = self.client.post(url, data)
        self.assertRedirects(
            response, f"/login/?next={url}", fetch_redirect_response=False
        )

        self.local_user.groups.clear()
        self.client.force_login(self.local_user)
        self.assertEqual(self.client.post(url, data).status_code, 403)
        self.connector.refresh_from_db()
        self.assertTrue(self.connector.active)

    def test_single_connector_mutation_routes_require_permission_and_post(self):
        """Every existing mutation route has the same admin authorization."""
        urls = self.connector_mutation_urls()
        for url in urls:
            with self.subTest(url=url, session="anonymous"):
                response = self.client.post(url)
                self.assertRedirects(
                    response, f"/login/?next={url}", fetch_redirect_response=False
                )

        self.local_user.groups.clear()
        self.client.force_login(self.local_user)
        for url in urls:
            with self.subTest(url=url, session="unauthorized"):
                self.assertEqual(self.client.post(url).status_code, 403)

        self.local_user.groups.add(Group.objects.get(name="admin"))
        self.client.force_login(self.local_user)
        for url in urls:
            with self.subTest(url=url, session="admin"):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 405)
                self.assertEqual(response.headers["Allow"], "POST")

        self.connector.refresh_from_db()
        self.assertTrue(self.connector.active)
        self.assertEqual(self.connector.priority, 2)

    def test_single_connector_mutation_routes_enforce_csrf(self):
        """Reject missing CSRF tokens and retain the authorized POST flow."""
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.local_user)
        for url in self.connector_mutation_urls():
            with self.subTest(url=url):
                self.assertEqual(client.post(url, {"priority": 9}).status_code, 403)

        self.connector.refresh_from_db()
        self.assertTrue(self.connector.active)
        self.assertEqual(self.connector.priority, 2)

        settings_url = reverse("settings-connectors")
        self.assertEqual(client.get(settings_url).status_code, 200)
        response = client.post(
            reverse("settings-deactivate-connector", args=[self.connector.pk]),
            {"csrfmiddlewaretoken": client.cookies["csrftoken"].value},
        )
        self.assertRedirects(response, "/settings/connectors/")
        self.connector.refresh_from_db()
        self.assertFalse(self.connector.active)
        self.assertEqual(self.connector.deactivation_reason, "manual")

    def connector_mutation_urls(self):
        """Build the existing individual and create action URLs."""
        return [
            reverse(name, args=[self.connector.pk])
            for name in (
                "settings-activate-connector",
                "settings-deactivate-connector",
                "settings-connector-priority",
                "settings-update-connector",
            )
        ] + [reverse("settings-create-connector")]
