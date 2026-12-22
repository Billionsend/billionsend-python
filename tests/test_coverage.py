"""Every operation of the snapshot is reachable through the SDK, and nothing else is.

``CALLS`` maps each (method, path) of the contract to the SDK call that serves
it. The test runs every call through the contract mock, with the sync and the
async client, and compares the operations hit with the snapshot: an operation
the SDK does not reach, or a request outside the contract, fails.
"""

from __future__ import annotations

import inspect
import json
from collections.abc import Callable
from typing import Any

from billionsend import AsyncBillionSend, BillionSend

from .api import snake
from .contract import OPERATION_KEYS, OPERATIONS, SNAPSHOT, ContractMock, example

ID = "6a1f1d38-3c55-4a4e-9a57-0f2b3c4d5e6f"
ID2 = "7b2e2e49-4d66-4b5f-8b68-1a3c4d5e6f70"
INBOX = "support@example.com"
# The 8-byte PNG signature and a minimal IHDR: enough for a file the SDK only forwards.
PNG = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00"

Call = Callable[[Any, Any], Any]

CALLS: dict[tuple[str, str], Call] = {
    # Emails
    ("POST", "/emails"): lambda c, b: c.emails.send(b, idempotency_key="key-1"),
    ("POST", "/emails/batch"): lambda c, b: c.emails.batch(b, idempotency_key="key-2"),
    ("GET", "/emails"): lambda c, b: c.emails.list(limit=10),
    ("GET", "/emails/{id}"): lambda c, b: c.emails.get(ID),
    ("PATCH", "/emails/{id}"): lambda c, b: c.emails.update(ID, b),
    ("DELETE", "/emails/{id}"): lambda c, b: c.emails.delete(ID),
    ("POST", "/emails/{id}/cancel"): lambda c, b: c.emails.cancel(ID),
    ("GET", "/emails/{id}/insights"): lambda c, b: c.emails.insights(ID),
    ("GET", "/emails/metrics"): lambda c, b: c.emails.metrics(metrics=["sent", "delivered"]),
    ("GET", "/emails/receiving"): lambda c, b: c.emails.receiving.list(unread=True),
    ("GET", "/emails/receiving/{id}"): lambda c, b: c.emails.receiving.get(ID),
    ("DELETE", "/emails/receiving/{id}"): lambda c, b: c.emails.receiving.delete(ID),
    ("POST", "/emails/receiving/{id}/reply"): lambda c, b: c.emails.receiving.reply(ID, b),
    ("POST", "/emails/receiving/{id}/forward"): lambda c, b: c.emails.receiving.forward(ID, b),
    ("GET", "/emails/receiving/{email_id}/attachments"): lambda c, b: (
        c.emails.receiving.attachments.list(ID)
    ),
    ("GET", "/emails/receiving/{email_id}/attachments/{id}"): lambda c, b: (
        c.emails.receiving.attachments.get(ID, ID2)
    ),
    ("GET", "/emails/receiving/{email_id}/attachments/{id}/text"): lambda c, b: (
        c.emails.receiving.attachments.text(ID, ID2)
    ),
    ("GET", "/emails/{email_id}/attachments"): lambda c, b: c.emails.attachments.list(ID),
    ("GET", "/emails/{email_id}/attachments/{id}"): lambda c, b: c.emails.attachments.get(ID, ID2),
    ("POST", "/emails/{id}/share"): lambda c, b: c.emails.share(ID, b),
    ("DELETE", "/emails/{id}/share"): lambda c, b: c.emails.unshare(ID),
    ("GET", "/emails/metrics/links"): lambda c, b: c.emails.metrics.links(limit=5),
    ("GET", "/emails/metrics/countries"): lambda c, b: c.emails.metrics.countries(domain_id=[ID]),
    ("GET", "/emails/metrics/clients"): lambda c, b: c.emails.metrics.clients(
        start_date="2026-01-01", end_date="2026-01-31"
    ),
    # Domains
    ("POST", "/domains"): lambda c, b: c.domains.create(b),
    ("GET", "/domains"): lambda c, b: c.domains.list(),
    ("GET", "/domains/{id}"): lambda c, b: c.domains.get(ID),
    ("PATCH", "/domains/{id}"): lambda c, b: c.domains.update(ID, b),
    ("DELETE", "/domains/{id}"): lambda c, b: c.domains.delete(ID),
    ("POST", "/domains/{id}/verify"): lambda c, b: c.domains.verify(ID),
    ("POST", "/domains/claim"): lambda c, b: c.domains.claims.create(b),
    ("GET", "/domains/{id}/claim"): lambda c, b: c.domains.claims.get(ID),
    ("POST", "/domains/{id}/claim/verify"): lambda c, b: c.domains.claims.verify(ID),
    ("PUT", "/domains/{id}/unsubscribe-page/logo"): lambda c, b: (
        c.domains.unsubscribe_page.logo.upload(ID, b)
    ),
    ("DELETE", "/domains/{id}/unsubscribe-page/logo"): lambda c, b: (
        c.domains.unsubscribe_page.logo.delete(ID)
    ),
    # Brand
    ("GET", "/brand"): lambda c, b: c.brand.get(),
    ("PATCH", "/brand"): lambda c, b: c.brand.update(b),
    ("PUT", "/brand/logo"): lambda c, b: c.brand.logo.upload(b),
    ("DELETE", "/brand/logo"): lambda c, b: c.brand.logo.delete(),
    # API keys
    ("POST", "/api-keys"): lambda c, b: c.api_keys.create(b),
    ("GET", "/api-keys"): lambda c, b: c.api_keys.list(),
    ("DELETE", "/api-keys/{id}"): lambda c, b: c.api_keys.delete(ID),
    ("PATCH", "/api-keys/{id}"): lambda c, b: c.api_keys.update(ID, b),
    # Contacts
    ("POST", "/contacts"): lambda c, b: c.contacts.create(b),
    ("GET", "/contacts"): lambda c, b: c.contacts.list(),
    ("POST", "/contacts/batch"): lambda c, b: c.contacts.batch.create(
        b, on_conflict="upsert", batch_validation="permissive"
    ),
    ("POST", "/contacts/batch/get"): lambda c, b: c.contacts.batch.get(b),
    ("POST", "/contacts/batch/remove"): lambda c, b: c.contacts.batch.remove(b),
    ("GET", "/contacts/{id}"): lambda c, b: c.contacts.get(ID),
    ("PATCH", "/contacts/{id}"): lambda c, b: c.contacts.update(ID, b),
    ("DELETE", "/contacts/{id}"): lambda c, b: c.contacts.delete(ID, erase=True),
    ("POST", "/contacts/{id}/preferences-link"): lambda c, b: c.contacts.preferences_link(ID),
    ("GET", "/contacts/{id}/topics"): lambda c, b: c.contacts.topics.list(ID),
    ("PATCH", "/contacts/{id}/topics"): lambda c, b: c.contacts.topics.update(ID, b),
    ("POST", "/contacts/{id}/segments/{segmentId}"): lambda c, b: c.contacts.segments.add(ID, ID2),
    ("DELETE", "/contacts/{id}/segments/{segmentId}"): lambda c, b: c.contacts.segments.remove(
        ID, ID2
    ),
    ("GET", "/contacts/{id}/segments"): lambda c, b: c.contacts.segments.list(ID, limit=5),
    ("POST", "/contacts/imports"): lambda c, b: c.contacts.imports.create(b),
    ("GET", "/contacts/imports"): lambda c, b: c.contacts.imports.list(status="completed"),
    ("GET", "/contacts/imports/{id}"): lambda c, b: c.contacts.imports.get(ID),
    # Audiences
    ("POST", "/audiences/{audienceId}/contacts"): lambda c, b: c.audiences.contacts.create(ID, b),
    ("GET", "/audiences/{audienceId}/contacts/{id}"): lambda c, b: c.audiences.contacts.get(
        ID, ID2
    ),
    ("PATCH", "/audiences/{audienceId}/contacts/{id}"): lambda c, b: c.audiences.contacts.update(
        ID, ID2, b
    ),
    ("DELETE", "/audiences/{audienceId}/contacts/{id}"): lambda c, b: c.audiences.contacts.delete(
        ID, ID2, erase="false"
    ),
    # Contact properties
    ("POST", "/contact-properties"): lambda c, b: c.contact_properties.create(b),
    ("GET", "/contact-properties"): lambda c, b: c.contact_properties.list(),
    ("GET", "/contact-properties/{id}"): lambda c, b: c.contact_properties.get(ID),
    ("PATCH", "/contact-properties/{id}"): lambda c, b: c.contact_properties.update(ID, b),
    ("DELETE", "/contact-properties/{id}"): lambda c, b: c.contact_properties.delete(ID),
    # Segments
    ("POST", "/segments"): lambda c, b: c.segments.create(b),
    ("GET", "/segments"): lambda c, b: c.segments.list(),
    ("GET", "/segments/{id}"): lambda c, b: c.segments.get(ID),
    ("PATCH", "/segments/{id}"): lambda c, b: c.segments.update(ID, b),
    ("DELETE", "/segments/{id}"): lambda c, b: c.segments.delete(ID),
    ("GET", "/segments/{id}/contacts"): lambda c, b: c.segments.contacts.list(ID),
    # Topics
    ("POST", "/topics"): lambda c, b: c.topics.create(b),
    ("GET", "/topics"): lambda c, b: c.topics.list(),
    ("GET", "/topics/{id}"): lambda c, b: c.topics.get(ID),
    ("PATCH", "/topics/{id}"): lambda c, b: c.topics.update(ID, b),
    ("DELETE", "/topics/{id}"): lambda c, b: c.topics.delete(ID),
    # Broadcasts
    ("POST", "/broadcasts"): lambda c, b: c.broadcasts.create(b),
    ("GET", "/broadcasts"): lambda c, b: c.broadcasts.list(),
    ("GET", "/broadcasts/{id}"): lambda c, b: c.broadcasts.get(ID),
    ("PATCH", "/broadcasts/{id}"): lambda c, b: c.broadcasts.update(ID, b),
    ("DELETE", "/broadcasts/{id}"): lambda c, b: c.broadcasts.delete(ID),
    ("POST", "/broadcasts/{id}/send"): lambda c, b: c.broadcasts.send(ID, b),
    ("POST", "/broadcasts/{id}/estimate"): lambda c, b: c.broadcasts.estimate(ID, b),
    ("POST", "/broadcasts/{id}/duplicate"): lambda c, b: c.broadcasts.duplicate(ID),
    ("POST", "/broadcasts/{id}/cancel"): lambda c, b: c.broadcasts.cancel(ID),
    ("POST", "/broadcast-groups"): lambda c, b: c.broadcast_groups.create(b),
    ("GET", "/broadcast-groups"): lambda c, b: c.broadcast_groups.list(limit=5),
    ("GET", "/broadcast-groups/{id}"): lambda c, b: c.broadcast_groups.get(ID),
    ("PATCH", "/broadcast-groups/{id}"): lambda c, b: c.broadcast_groups.update(ID, b),
    ("DELETE", "/broadcast-groups/{id}"): lambda c, b: c.broadcast_groups.remove(ID),
    ("POST", "/broadcast-groups/{id}/send"): lambda c, b: c.broadcast_groups.send(ID, b),
    ("POST", "/broadcast-groups/{id}/cancel"): lambda c, b: c.broadcast_groups.cancel(ID),
    ("GET", "/broadcasts/{id}/recipients"): lambda c, b: c.broadcasts.recipients(ID, type="sent"),
    ("GET", "/broadcasts/{id}/clicked-links"): lambda c, b: c.broadcasts.clicked_links(ID),
    # Templates
    ("POST", "/templates"): lambda c, b: c.templates.create(b),
    ("GET", "/templates"): lambda c, b: c.templates.list(),
    ("GET", "/templates/{id}"): lambda c, b: c.templates.get(ID),
    ("PATCH", "/templates/{id}"): lambda c, b: c.templates.update(ID, b),
    ("DELETE", "/templates/{id}"): lambda c, b: c.templates.delete(ID),
    ("POST", "/templates/{id}/publish"): lambda c, b: c.templates.publish(ID),
    ("POST", "/templates/{id}/duplicate"): lambda c, b: c.templates.duplicate(ID),
    # Webhooks
    ("POST", "/webhooks"): lambda c, b: c.webhooks.create(b),
    ("GET", "/webhooks"): lambda c, b: c.webhooks.list(),
    ("GET", "/webhooks/{id}"): lambda c, b: c.webhooks.get(ID),
    ("PATCH", "/webhooks/{id}"): lambda c, b: c.webhooks.update(ID, b),
    ("DELETE", "/webhooks/{id}"): lambda c, b: c.webhooks.delete(ID),
    ("POST", "/webhooks/{id}/signing-secret/rotate"): lambda c, b: c.webhooks.rotate_signing_secret(
        ID, b
    ),
    ("GET", "/webhooks/{id}/events"): lambda c, b: c.webhooks.events.list(ID),
    ("GET", "/webhooks/{id}/events/{event_id}"): lambda c, b: c.webhooks.events.get(ID, ID2),
    ("POST", "/webhooks/{id}/events/{event_id}/replay"): lambda c, b: c.webhooks.events.replay(
        ID, ID2
    ),
    ("GET", "/webhooks/{id}/events/{event_id}/attempts"): lambda c, b: (
        c.webhooks.events.attempts.list(ID, ID2)
    ),
    # Suppressions
    ("POST", "/suppressions"): lambda c, b: c.suppressions.create(b),
    ("GET", "/suppressions"): lambda c, b: c.suppressions.list(origin="bounce"),
    ("GET", "/suppressions/{id}"): lambda c, b: c.suppressions.get(ID),
    ("DELETE", "/suppressions/{id}"): lambda c, b: c.suppressions.delete(ID),
    ("POST", "/suppressions/batch/add"): lambda c, b: c.suppressions.batch.add(b),
    ("POST", "/suppressions/batch/remove"): lambda c, b: c.suppressions.batch.remove(b),
    # Unsubscribes
    ("POST", "/unsubscribes"): lambda c, b: c.unsubscribes.create(b),
    ("GET", "/unsubscribes"): lambda c, b: c.unsubscribes.list(domain_id=ID),
    ("POST", "/unsubscribes/resubscribe"): lambda c, b: c.unsubscribes.resubscribe(b),
    # Verifications
    ("GET", "/verifications/availability"): lambda c, b: c.verifications.availability(),
    ("POST", "/verifications/estimate"): lambda c, b: c.verifications.estimate(b),
    ("POST", "/verifications"): lambda c, b: c.verifications.create(b),
    ("GET", "/verifications"): lambda c, b: c.verifications.list(),
    ("GET", "/verifications/{id}"): lambda c, b: c.verifications.get(ID),
    # Usage and deliverability
    ("GET", "/usage"): lambda c, b: c.usage.get(),
    ("GET", "/logs"): lambda c, b: c.logs.list(limit=5),
    ("GET", "/logs/{id}"): lambda c, b: c.logs.get(ID),
    ("GET", "/oauth/grants"): lambda c, b: c.oauth_grants.list(),
    ("DELETE", "/oauth/grants/{id}"): lambda c, b: c.oauth_grants.revoke(ID),
    # Custom events
    ("POST", "/events"): lambda c, b: c.events.create(b),
    ("GET", "/events"): lambda c, b: c.events.list(),
    ("POST", "/events/send"): lambda c, b: c.events.send(b, idempotency_key="key-5"),
    ("GET", "/events/{id_or_name}"): lambda c, b: c.events.get("order.paid"),
    ("PATCH", "/events/{id_or_name}"): lambda c, b: c.events.update("order.paid", b),
    ("DELETE", "/events/{id_or_name}"): lambda c, b: c.events.remove("order.paid"),
    # Automations
    ("POST", "/automations"): lambda c, b: c.automations.create(b),
    ("GET", "/automations"): lambda c, b: c.automations.list(status="enabled"),
    ("POST", "/automations/validate"): lambda c, b: c.automations.validate(b),
    ("GET", "/automations/{id}"): lambda c, b: c.automations.get(ID),
    ("PATCH", "/automations/{id}"): lambda c, b: c.automations.update(ID, b),
    ("DELETE", "/automations/{id}"): lambda c, b: c.automations.remove(ID),
    ("POST", "/automations/{id}/duplicate"): lambda c, b: c.automations.duplicate(ID),
    ("POST", "/automations/{id}/stop"): lambda c, b: c.automations.stop(ID),
    ("POST", "/automations/{id}/simulate"): lambda c, b: c.automations.simulate(ID, b),
    ("GET", "/automations/{id}/metrics"): lambda c, b: c.automations.metrics(ID),
    ("GET", "/automations/{id}/runs"): lambda c, b: c.automations.runs.list(ID, status="running"),
    ("GET", "/automations/{id}/runs/{run_id}"): lambda c, b: c.automations.runs.get(ID, ID2),
    ("POST", "/automations/{id}/runs/{run_id}/cancel"): lambda c, b: c.automations.runs.cancel(
        ID, ID2
    ),
    ("GET", "/deliverability"): lambda c, b: c.deliverability.get(),
    # Inboxes
    ("POST", "/inboxes"): lambda c, b: c.inboxes.create(b),
    ("GET", "/inboxes"): lambda c, b: c.inboxes.list(kind="agent", limit=5),
    ("GET", "/inboxes/{inbox_id}"): lambda c, b: c.inboxes.get(INBOX),
    ("PATCH", "/inboxes/{inbox_id}"): lambda c, b: c.inboxes.update(INBOX, b),
    ("DELETE", "/inboxes/{inbox_id}"): lambda c, b: c.inboxes.delete(INBOX),
    ("POST", "/inboxes/{inbox_id}/emails"): lambda c, b: c.inboxes.send(INBOX, b),
    ("GET", "/inboxes/events"): lambda c, b: c.inboxes.events.stream(max_reconnects=0),
    ("GET", "/inboxes/{inbox_id}/events"): lambda c, b: c.inboxes.events.stream_inbox(
        INBOX, max_reconnects=0
    ),
    ("GET", "/inboxes/{inbox_id}/agent"): lambda c, b: c.inboxes.agent.get(INBOX),
    ("PATCH", "/inboxes/{inbox_id}/agent"): lambda c, b: c.inboxes.agent.update(INBOX, b),
    ("GET", "/inboxes/{inbox_id}/safety"): lambda c, b: c.inboxes.safety.get(INBOX),
    ("PATCH", "/inboxes/{inbox_id}/safety"): lambda c, b: c.inboxes.safety.update(INBOX, b),
    ("GET", "/inboxes/{inbox_id}/labels"): lambda c, b: c.inboxes.labels.list(INBOX),
    ("POST", "/inboxes/{inbox_id}/labels"): lambda c, b: c.inboxes.labels.create(INBOX, b),
    ("PATCH", "/inboxes/{inbox_id}/labels/{label_id}"): lambda c, b: c.inboxes.labels.update(
        INBOX, ID, b
    ),
    ("DELETE", "/inboxes/{inbox_id}/labels/{label_id}"): lambda c, b: c.inboxes.labels.delete(
        INBOX, ID
    ),
    ("GET", "/inboxes/{inbox_id}/threads"): lambda c, b: c.inboxes.threads.list(INBOX),
    ("GET", "/inboxes/{inbox_id}/threads/search"): lambda c, b: c.inboxes.threads.search(
        INBOX, query="invoice", from_="billing@example.com"
    ),
    ("GET", "/inboxes/{inbox_id}/threads/{thread_id}"): lambda c, b: c.inboxes.threads.get(
        INBOX, ID
    ),
    ("PATCH", "/inboxes/{inbox_id}/threads/{thread_id}"): lambda c, b: c.inboxes.threads.update(
        INBOX, ID, b
    ),
    ("DELETE", "/inboxes/{inbox_id}/threads/{thread_id}"): lambda c, b: c.inboxes.threads.delete(
        INBOX, ID
    ),
    ("POST", "/inboxes/{inbox_id}/threads/{thread_id}/labels"): lambda c, b: (
        c.inboxes.threads.labels.add(INBOX, ID, b)
    ),
    ("PUT", "/inboxes/{inbox_id}/threads/{thread_id}/labels"): lambda c, b: (
        c.inboxes.threads.labels.set(INBOX, ID, b)
    ),
    ("DELETE", "/inboxes/{inbox_id}/threads/{thread_id}/labels/{label_id}"): lambda c, b: (
        c.inboxes.threads.labels.remove(INBOX, ID, ID2)
    ),
    ("GET", "/inboxes/{inbox_id}/threads/{thread_id}/emails"): lambda c, b: (
        c.inboxes.threads.emails.list(INBOX, ID)
    ),
    ("GET", "/inboxes/{inbox_id}/threads/{thread_id}/emails/{email_id}"): lambda c, b: (
        c.inboxes.threads.emails.get(INBOX, ID, ID2)
    ),
    ("POST", "/inboxes/{inbox_id}/threads/{thread_id}/emails/{email_id}/reply"): lambda c, b: (
        c.inboxes.threads.emails.reply(INBOX, ID, ID2, b, idempotency_key="key-3")
    ),
    ("POST", "/inboxes/{inbox_id}/threads/{thread_id}/emails/{email_id}/forward"): lambda c, b: (
        c.inboxes.threads.emails.forward(INBOX, ID, ID2, b)
    ),
    ("GET", "/inboxes/{inbox_id}/quarantine"): lambda c, b: c.inboxes.quarantine.list(INBOX),
    ("POST", "/inboxes/{inbox_id}/quarantine/{email_id}/release"): lambda c, b: (
        c.inboxes.quarantine.release(INBOX, ID, b)
    ),
    ("GET", "/inboxes/{inbox_id}/codes/latest"): lambda c, b: c.inboxes.codes.latest(
        INBOX, wait="30"
    ),
    ("POST", "/inboxes/{inbox_id}/drafts"): lambda c, b: c.inboxes.drafts.create(INBOX, b),
    ("GET", "/inboxes/{inbox_id}/drafts"): lambda c, b: c.inboxes.drafts.list(INBOX),
    ("GET", "/inboxes/{inbox_id}/drafts/{draft_id}"): lambda c, b: c.inboxes.drafts.get(INBOX, ID),
    ("PATCH", "/inboxes/{inbox_id}/drafts/{draft_id}"): lambda c, b: c.inboxes.drafts.update(
        INBOX, ID, b
    ),
    ("DELETE", "/inboxes/{inbox_id}/drafts/{draft_id}"): lambda c, b: c.inboxes.drafts.delete(
        INBOX, ID
    ),
    ("POST", "/inboxes/{inbox_id}/drafts/{draft_id}/send"): lambda c, b: c.inboxes.drafts.send(
        INBOX, ID, idempotency_key="key-4"
    ),
    ("POST", "/inboxes/{inbox_id}/drafts/{draft_id}/reject"): lambda c, b: c.inboxes.drafts.reject(
        INBOX, ID
    ),
    # Broadcast controls, template versions, domain connect, webhook test
    ("POST", "/broadcasts/{id}/pause"): lambda c, b: c.broadcasts.pause(ID),
    ("POST", "/broadcasts/{id}/resume"): lambda c, b: c.broadcasts.resume(ID),
    ("POST", "/broadcasts/{id}/unschedule"): lambda c, b: c.broadcasts.unschedule(ID),
    ("POST", "/broadcasts/{id}/test"): lambda c, b: c.broadcasts.test(ID),
    ("POST", "/templates/{id}/versions/{version}/restore"): lambda c, b: (
        c.templates.versions.restore(ID, 3)
    ),
    ("GET", "/domains/{id}/connect"): lambda c, b: c.domains.connect(ID),
    ("POST", "/domains/{id}/forge"): lambda c, b: c.domains.forge.enable(ID),
    ("POST", "/webhooks/{id}/test"): lambda c, b: c.webhooks.test(ID),
    ("POST", "/contacts/unreachable/delete"): lambda c, b: c.contacts.unreachable.remove(),
    ("POST", "/events/inbox/{id}/replay"): lambda c, b: c.events.inbox.replay(ID),
    ("POST", "/events/inbox/replay-dead"): lambda c, b: c.events.inbox.replay_dead(),
    ("POST", "/automations/{id}/runs/{run_id}/retry"): lambda c, b: c.automations.runs.retry(
        ID, ID2
    ),
    ("POST", "/automations/{id}/runs/retry-failed"): lambda c, b: c.automations.runs.retry_failed(
        ID, b
    ),
    # Billing, team, notifications, exports
    ("GET", "/billing"): lambda c, b: c.billing.get(),
    ("GET", "/billing/plans"): lambda c, b: c.billing.plans.list(),
    ("POST", "/billing/plan"): lambda c, b: c.billing.plan.change(b),
    ("PUT", "/billing/overage"): lambda c, b: c.billing.overage.set(b),
    ("PUT", "/billing/addons"): lambda c, b: c.billing.addons.set(b),
    ("POST", "/billing/cancel"): lambda c, b: c.billing.subscription.cancel(),
    ("POST", "/billing/resume"): lambda c, b: c.billing.subscription.resume(),
    ("POST", "/billing/portal"): lambda c, b: c.billing.portal.create(),
    ("GET", "/billing/invoices"): lambda c, b: c.billing.invoices.list(limit=5),
    ("GET", "/team"): lambda c, b: c.team.get(),
    ("PATCH", "/team"): lambda c, b: c.team.update(b),
    ("GET", "/team/members"): lambda c, b: c.team.members.list(),
    ("PATCH", "/team/members/{user_id}"): lambda c, b: c.team.members.update(ID, b),
    ("DELETE", "/team/members/{user_id}"): lambda c, b: c.team.members.remove(ID),
    ("GET", "/team/invitations"): lambda c, b: c.team.invitations.list(),
    ("POST", "/team/invitations"): lambda c, b: c.team.invitations.create(b),
    ("DELETE", "/team/invitations/{id}"): lambda c, b: c.team.invitations.revoke(ID),
    ("POST", "/team/invitations/{id}/send-again"): lambda c, b: c.team.invitations.send_again(ID),
    ("GET", "/notifications"): lambda c, b: c.notifications.get(),
    ("PUT", "/notifications/preferences"): lambda c, b: c.notifications.preferences.set(b),
    ("POST", "/notifications/addresses"): lambda c, b: c.notifications.addresses.add(b),
    ("POST", "/notifications/addresses/{id}/send-again"): lambda c, b: (
        c.notifications.addresses.send_again(ID)
    ),
    ("DELETE", "/notifications/addresses/{id}"): lambda c, b: c.notifications.addresses.remove(ID),
    ("POST", "/exports"): lambda c, b: c.exports.create(b),
    ("GET", "/exports/{id}"): lambda c, b: c.exports.get(ID),
    # Inbox forwarding, filters, webhook, assignment, import
    ("GET", "/inboxes/{inbox_id}/forward-addresses"): lambda c, b: c.inboxes.forward_addresses.list(
        INBOX
    ),
    ("POST", "/inboxes/{inbox_id}/forward-addresses"): lambda c, b: (
        c.inboxes.forward_addresses.create(INBOX, b)
    ),
    ("POST", "/inboxes/{inbox_id}/forward-addresses/{address_id}/confirmation"): lambda c, b: (
        c.inboxes.forward_addresses.send_confirmation(INBOX, ID)
    ),
    ("DELETE", "/inboxes/{inbox_id}/forward-addresses/{address_id}"): lambda c, b: (
        c.inboxes.forward_addresses.delete(INBOX, ID)
    ),
    ("PUT", "/inboxes/{inbox_id}/filters"): lambda c, b: c.inboxes.filters.set(INBOX, b),
    ("PUT", "/inboxes/{inbox_id}/webhook"): lambda c, b: c.inboxes.webhook.set(INBOX, b),
    ("PUT", "/inboxes/{inbox_id}/threads/{thread_id}/assignee"): lambda c, b: (
        c.inboxes.threads.assign(INBOX, ID, b)
    ),
    ("POST", "/inboxes/{inbox_id}/messages/import"): lambda c, b: c.inboxes.messages.import_(
        INBOX, b, received_at="2024-05-01T10:00:00Z"
    ),
    # Agent
    ("POST", "/agent/signup"): lambda c, b: c.agent.signup(b),
    ("POST", "/agent/signup/verify"): lambda c, b: c.agent.verify(b),
    ("GET", "/agent/status"): lambda c, b: c.agent.status(),
    ("POST", "/agent/claim-email"): lambda c, b: c.agent.claim_email(),
    ("GET", "/agent/billing"): lambda c, b: c.agent.billing.get(),
    ("POST", "/agent/billing/plan"): lambda c, b: c.agent.billing.subscribe(b),
    ("POST", "/agent/billing/invoice"): lambda c, b: c.agent.billing.pay_invoice(),
    ("POST", "/agent/billing/cancel"): lambda c, b: c.agent.billing.cancel(b),
    # Pods, AI editor, identity, calendar
    ("POST", "/pods"): lambda c, b: c.pods.create(b),
    ("GET", "/pods"): lambda c, b: c.pods.list(limit=5, client_id="customer-7"),
    ("GET", "/pods/{pod_id}"): lambda c, b: c.pods.get(ID),
    ("PATCH", "/pods/{pod_id}"): lambda c, b: c.pods.update(ID, b),
    ("DELETE", "/pods/{pod_id}"): lambda c, b: c.pods.delete(ID),
    ("GET", "/pods/{pod_id}/usage"): lambda c, b: c.pods.usage.get(ID),
    ("POST", "/templates/ai/draft"): lambda c, b: c.templates.ai.draft(b),
    ("POST", "/templates/ai/review"): lambda c, b: c.templates.ai.review(b),
    ("GET", "/inboxes/{inbox_id}/identity"): lambda c, b: c.inboxes.identity.get(INBOX),
    ("PATCH", "/inboxes/{inbox_id}/identity"): lambda c, b: c.inboxes.identity.update(INBOX, b),
    ("POST", "/inboxes/{inbox_id}/identity/authorize"): lambda c, b: c.inboxes.identity.authorize(
        INBOX, b
    ),
    ("GET", "/inboxes/{inbox_id}/calendar"): lambda c, b: c.inboxes.calendar.get(INBOX),
    ("PATCH", "/inboxes/{inbox_id}/calendar"): lambda c, b: c.inboxes.calendar.update(
        INBOX, b, if_match='"v3"'
    ),
    ("GET", "/inboxes/{inbox_id}/calendar/events"): lambda c, b: c.inboxes.calendar.list_events(
        INBOX, limit=5, page_token="next"
    ),
    ("POST", "/inboxes/{inbox_id}/calendar/events"): lambda c, b: c.inboxes.calendar.create_event(
        INBOX, b
    ),
    ("GET", "/inboxes/{inbox_id}/calendar/agenda"): lambda c, b: c.inboxes.calendar.get_agenda(
        INBOX, after="2026-12-01T00:00:00Z", before="2026-12-08T00:00:00Z"
    ),
    ("GET", "/inboxes/{inbox_id}/calendar/events/{event_id}"): lambda c, b: (
        c.inboxes.calendar.get_event(INBOX, ID)
    ),
    ("PATCH", "/inboxes/{inbox_id}/calendar/events/{event_id}"): lambda c, b: (
        c.inboxes.calendar.update_event(INBOX, ID, b, if_match='"v3"')
    ),
    ("DELETE", "/inboxes/{inbox_id}/calendar/events/{event_id}"): lambda c, b: (
        c.inboxes.calendar.delete_event(INBOX, ID, send_invites="true", if_match='"v3"')
    ),
    ("GET", "/inboxes/{inbox_id}/calendar/events/{event_id}/instances"): lambda c, b: (
        c.inboxes.calendar.list_event_instances(INBOX, ID, limit=10)
    ),
    ("POST", "/inboxes/{inbox_id}/calendar/events/{event_id}/respond"): lambda c, b: (
        c.inboxes.calendar.respond_to_event(INBOX, ID, b, if_match='"v3"')
    ),
}

# The raw message ``inboxes.messages.import_`` sends as ``message/rfc822``.
RFC822 = b"From: ana@example.com\r\nTo: support@example.com\r\nSubject: Old\r\n\r\nHello\r\n"

# Operations that only ever answer an error (no success response in the contract).
ERROR_ONLY = {o.key for o in OPERATIONS if not o.has_success()}


# Bodies of the multipart operations (the file, then the JSON-encoded text fields).
FORMS: dict[tuple[str, str], Any] = {
    ("POST", "/contacts/imports"): {
        "file": ("contacts.csv", b"Email,First Name\nada@example.com,Ada\n"),
        "column_map": json.dumps({"email": "Email", "first_name": "First Name"}),
        "on_conflict": "skip",
        "segments": json.dumps([{"id": ID}]),
    },
    ("PUT", "/domains/{id}/unsubscribe-page/logo"): {"file": ("logo.png", PNG, "image/png")},
    ("PUT", "/brand/logo"): {"file": ("logo.webp", b"RIFF\x1a\x00\x00\x00WEBPVP8 ", "image/webp")},
}


def body_for(key: tuple[str, str]) -> Any:
    op = next(o for o in OPERATIONS if o.key == key)
    request_body = op.spec.get("requestBody")
    if request_body is None:
        return None
    if "multipart/form-data" in request_body["content"]:
        return FORMS[key]
    if "message/rfc822" in request_body["content"]:
        return RFC822
    return example(request_body["content"]["application/json"]["schema"], full=False)


def test_table_matches_the_contract() -> None:
    assert len(OPERATION_KEYS) == 267
    assert set(CALLS) == OPERATION_KEYS


def _check_result(key: tuple[str, str], result: Any, mock: ContractMock) -> None:
    from .contract import validate

    op = next(o for o in OPERATIONS if o.key == key)
    _, media, schema = op.success()
    if media == "application/json" and schema is not None:
        validate(result, schema, f"{key} result")
        assert mock.last.operation.key == key


def test_every_operation_sync(client: BillionSend, mock: ContractMock) -> None:
    from billionsend import BillionSendError, EventStream

    for key, call in CALLS.items():
        if key in ERROR_ONLY:
            try:
                call(client, body_for(key))
            except BillionSendError:
                pass
            else:  # pragma: no cover - the contract answers an error
                raise AssertionError(f"{key} should have raised")
            continue
        result = call(client, body_for(key))
        if isinstance(result, EventStream):
            with result:
                events = list(result)
            assert events
            assert events[0].event == "inbox.email.received"
            continue
        _check_result(key, result, mock)
    assert mock.hits == OPERATION_KEYS


async def test_every_operation_async(async_client: AsyncBillionSend, mock: ContractMock) -> None:
    from billionsend import AsyncEventStream, BillionSendError

    for key, call in CALLS.items():
        if key in ERROR_ONLY:
            try:
                await call(async_client, body_for(key))
            except BillionSendError:
                pass
            else:  # pragma: no cover
                raise AssertionError(f"{key} should have raised")
            continue
        result = call(async_client, body_for(key))
        assert inspect.isawaitable(result), f"{key}: async method must be awaited"
        result = await result
        if isinstance(result, AsyncEventStream):
            async with result:
                events = [e async for e in result]
            assert events
            continue
        _check_result(key, result, mock)
    assert mock.hits == OPERATION_KEYS


def _public_methods(resource: Any, prefix: str) -> set[str]:
    names: set[str] = set()
    for name, value in vars(resource).items():
        if not name.startswith("_") and type(value).__name__.endswith("Resource"):
            names |= _public_methods(value, f"{prefix}.{name}")
    for name, _ in inspect.getmembers(type(resource), inspect.isfunction):
        if name == "__call__":  # an operation named like its child resource (emails.metrics)
            names.add(prefix)
        elif not name.startswith("_"):
            names.add(f"{prefix}.{name}")
    return names


def test_sync_and_async_have_the_same_surface() -> None:
    sync = BillionSend("bs_x")
    async_ = AsyncBillionSend("bs_x")
    resources = [n for n, v in vars(sync).items() if type(v).__name__.endswith("Resource")]
    sync_methods: set[str] = set()
    async_methods: set[str] = set()
    for name in resources:
        sync_methods |= _public_methods(getattr(sync, name), name)
        async_methods |= _public_methods(getattr(async_, name), name)
    assert sync_methods == async_methods
    operations = {m for m in sync_methods if not m.endswith("_all")}
    assert len(operations) == len(OPERATION_KEYS) == 267


def test_idempotency_key_where_the_contract_declares_it() -> None:
    """Operations declaring the Idempotency-Key header take ``idempotency_key``; no other does."""
    client = BillionSend("bs_x")
    raw = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    for path, item in raw["paths"].items():
        for method, op in item.items():
            declared = any(
                p["in"] == "header" and p["name"] == "Idempotency-Key"
                for p in op.get("parameters", [])
            )
            obj: Any = client
            for part in op["operationId"].split("."):
                obj = getattr(obj, snake(part))
            takes = "idempotency_key" in inspect.signature(obj).parameters
            assert takes == declared, (method.upper(), path)


def test_methods_are_named_after_operation_ids() -> None:
    """``CALLS`` reaches each operation through the method its operationId names."""
    raw = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    for path, item in raw["paths"].items():
        for method, op in item.items():
            dotted = ".".join(snake(part) for part in op["operationId"].split("."))
            source = inspect.getsource(CALLS[(method.upper(), path)])
            assert f"c.{dotted}(" in source, (method.upper(), path, dotted)


def _method(client: Any, operation_id: str) -> Any:
    obj: Any = client
    for part in operation_id.split("."):
        obj = getattr(obj, snake(part))
    return obj


def test_every_cursor_list_has_an_iterator() -> None:
    """A list taking ``after`` / ``before`` and answering ``has_more`` has a ``*_all`` iterator."""
    raw = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    sync, async_ = BillionSend("bs_x"), AsyncBillionSend("bs_x")
    lists = []
    for item in raw["paths"].values():
        op = item.get("get")
        if op is None:
            continue
        query = {p["name"] for p in op.get("parameters", []) if p["in"] == "query"}
        schema = op["responses"]["200"]["content"].get("application/json", {}).get("schema", {})
        ref = schema.get("$ref", "")
        page = raw["components"]["schemas"][ref.rsplit("/", 1)[-1]] if ref else schema
        if "after" in query and "has_more" in page.get("properties", {}):
            lists.append(op["operationId"])
            for client in (sync, async_):
                method = _method(client, op["operationId"])
                assert callable(getattr(method.__self__, method.__name__ + "_all", None)), op[
                    "operationId"
                ]
    assert len(lists) == 38
