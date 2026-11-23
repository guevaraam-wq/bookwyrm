"""manage book data sources"""

import logging

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect
from django.template.response import TemplateResponse
from django.utils.decorators import method_decorator
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy, ngettext
from django.views import View
from django.views.decorators.http import require_POST

from bookwyrm.connectors import create_finna_connector, create_libris_connector
from bookwyrm.connectors.settings import CONNECTORS
from bookwyrm.models import Connector


LOGGER = logging.getLogger(__name__)
MAX_BULK_CONNECTORS = 500
MAX_CONNECTOR_ID = 2**31 - 1  # Connector uses a PostgreSQL AutoField.


class BulkConnectorForm(forms.Form):
    """Validate the action and repeated connector IDs submitted by the settings page."""

    action = forms.ChoiceField(
        choices=(
            ("activate", gettext_lazy("Activate")),
            ("deactivate", gettext_lazy("Deactivate")),
        ),
        error_messages={
            "invalid_choice": gettext_lazy("Choose an activation action."),
            "required": gettext_lazy("Choose an activation action."),
        },
    )
    connector_ids = forms.Field(
        widget=forms.MultipleHiddenInput,
        error_messages={"required": gettext_lazy("Select at least one connector.")},
    )

    def clean_action(self) -> str:
        """Accept exactly one submitted action."""
        if len(self.data.getlist("action")) != 1:
            raise forms.ValidationError(_("Choose exactly one activation action."))
        return self.cleaned_data["action"]

    def clean_connector_ids(self) -> set[int]:
        """Reject oversized batches and malformed IDs before querying connectors."""
        ids = self.cleaned_data["connector_ids"]
        if len(ids) > MAX_BULK_CONNECTORS:
            raise forms.ValidationError(
                _("Select at most %(limit)d connectors."),
                params={"limit": MAX_BULK_CONNECTORS},
            )

        selection = set()
        for value in ids:
            if (
                not 1 <= len(value) <= 10
                or not value.isascii()
                or not value.isdecimal()
                or not 1 <= int(value) <= MAX_CONNECTOR_ID
            ):
                raise forms.ValidationError(_("Invalid connector selection."))
            selection.add(int(value))
        return selection


@method_decorator(login_required, name="dispatch")
@method_decorator(
    permission_required("bookwyrm.edit_instance_settings", raise_exception=True),
    name="dispatch",
)
class ConnectorSettings(View):
    """show connector settings page"""

    def get(self, request):
        """list of connectors"""

        return self.render_settings(request)

    def post(self, request):
        """Apply one activation action to the full validated selection."""
        form = BulkConnectorForm(request.POST)
        if not form.is_valid():
            error = next(iter(form.errors.values()))[0]
            return self.render_settings(
                request,
                bulk_error=error,
                selected_connector_ids=form.cleaned_data.get("connector_ids"),
            )

        ids = form.cleaned_data["connector_ids"]
        action = form.cleaned_data["action"]
        with transaction.atomic():
            connectors = list(
                Connector.objects.filter(pk__in=ids).order_by("pk").select_for_update()
            )
            if len(connectors) == len(ids):
                for connector in connectors:
                    if action == "activate":
                        connector.activate()
                    else:
                        connector.deactivate(reason="manual")
                transaction.on_commit(
                    lambda: LOGGER.info(
                        "Bulk connector action: actor_id=%s action=%s count=%s",
                        request.user.pk,
                        action,
                        len(ids),
                    )
                )

        if len(connectors) != len(ids):
            return self.render_settings(
                request,
                bulk_error=_("The connector selection is no longer valid."),
                selected_connector_ids=ids,
            )

        messages.success(
            request,
            ngettext(
                "Processed %(count)d connector.",
                "Processed %(count)d connectors.",
                len(ids),
            )
            % {"count": len(ids)},
            extra_tags="connector-bulk",
        )
        return redirect("settings-connectors")

    def render_settings(self, request, bulk_error=None, selected_connector_ids=None):
        """Render the connector list with optional batch validation feedback."""
        # connectors where the previous defaults need to be updated
        # for example when an API endpoint changes and we want admins
        # to update their connector settings

        update_connectors = Connector.objects.none()  # for now

        # example - this would pick up all openlibrary connectors where
        # the isbn_search_url is not "https://openlibrary.org/search.json?isbn="

        # update_connectors = Connector.objects.filter(
        #     connector_file="openlibrary"
        # ).exclude(isbn_search_url="https://openlibrary.org/search.json?isbn=")

        # book API source like Open Library etc
        other_connectors = (
            Connector.objects.exclude(connector_file="bookwyrm_connector")
            .order_by("name")
            .difference(update_connectors)
        )

        # other BookWyrm instances
        bookwrym_connectors = Connector.objects.filter(
            connector_file="bookwyrm_connector"
        ).order_by("-active", "latest_error", "identifier")

        # Optional and new connectors e.g. Finna
        # These are not yet Connector objects so we have to describe them in the
        # template at settings/connectors/available.html
        available_connectors = []
        for val in CONNECTORS:
            if Connector.objects.filter(connector_file=val).count() == 0:
                available_connectors.append(val)

        data = {
            "update_connectors": update_connectors,
            "bookwyrm_connectors": bookwrym_connectors,
            "other_connectors": other_connectors,
            "available_connectors": available_connectors,
            "bulk_error": bulk_error,
            "selected_connector_ids": selected_connector_ids or set(),
        }
        return TemplateResponse(
            request,
            "settings/connectors/connectors.html",
            data,
            status=400 if bulk_error else 200,
        )


@login_required
@permission_required("bookwyrm.edit_instance_settings", raise_exception=True)
@require_POST
def deactivate_connector(request, connector_id):
    """we don't want to use this connector"""

    connector = get_object_or_404(Connector, id=connector_id)
    connector.deactivate(reason="manual")
    return redirect("/settings/connectors/")


@login_required
@permission_required("bookwyrm.edit_instance_settings", raise_exception=True)
@require_POST
def activate_connector(request, connector_id: int):
    """oops changed our mind"""

    connector = get_object_or_404(Connector, id=connector_id)
    connector.activate()
    return redirect("/settings/connectors/")


@login_required
@permission_required("bookwyrm.edit_instance_settings", raise_exception=True)
@require_POST
def set_connector_priority(request, connector_id: int):
    """what order should connectors appear in?"""

    priority = request.POST.get("priority")
    connector = get_object_or_404(Connector, id=connector_id)
    connector.change_priority(priority=priority)
    return redirect("/settings/connectors/")


@login_required
@permission_required("bookwyrm.edit_instance_settings", raise_exception=True)
@require_POST
def update_connector(request, connector_id: int):
    """update connector info such as API endpoints"""

    connector = get_object_or_404(Connector, id=connector_id)
    # see models.Connector to determine what update() does
    connector.update()
    return redirect("/settings/connectors/")


@login_required
@permission_required("bookwyrm.edit_instance_settings", raise_exception=True)
@require_POST
def create_connector(request):
    """create a new optional connector"""

    connector_file = request.POST.get("connector_file")

    # if you add a new connector, add a check here
    # and make a create_xxx_connector() function in connector_manager.py
    if connector_file == "finna":
        create_finna_connector()
    elif connector_file == "libris":
        create_libris_connector()

    return redirect("/settings/connectors/")
