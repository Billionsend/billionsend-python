# Changelog

## 0.9.0 (2026-12-22)

The OpenAPI snapshot follows the published document (267 operations, up from 266).

- Agent sign-up takes two steps. `agent.signup` now answers `202` with `{"object": "agent_signup", "status": "verification_required", "id", "email", "expires_at"}`: it mails a six-digit code to `human_email` and no longer returns an inbox or an API key.
- New `agent.verify({"id": ..., "code": ..., "username": ...})` (`POST /agent/signup/verify`, no API key; `username` is optional): creates the account and answers with the inbox and the API key.

## 0.8.0 (2026-12-14)

The OpenAPI snapshot follows the published document (266 operations, up from 264).

- New `unsubscribes.resubscribe({"email": ..., "domain_id": ...})` (`POST /unsubscribes/resubscribe`): sends a branded confirmation email from that domain when the address has a domain-level opt-out, returning `202` with `{"object": "resubscribe_request", "status": ...}` (`"sent"`, `"not_unsubscribed"`, `"team_unsubscribed"`, or `"throttled"`). Only the recipient pressing Resubscribe on the hosted page removes the domain opt-out row.
- New `broadcasts.estimate(id, params=None)` (`POST /broadcasts/{id}/estimate`): runs every pre-send check and estimates when a draft broadcast would finish without sending.
- Tests: the operation count follows the snapshot (266).

## 0.7.0 (2026-12-01)

The OpenAPI snapshot follows the published document (264 operations, down from 266).

- Removed `agent.wallet` (`get`, `topup`): the API no longer publishes those two operations. An agent pays for its plan with `agent.billing.subscribe` and `agent.billing.pay_invoice`.
- Tests: the operation count follows the snapshot (264).

## 0.6.0 (2026-11-29)

The OpenAPI snapshot follows the published document (266 operations, up from 243). Nothing was removed.

- New resource `pods` for tenants of a platform: `create`, `list` (and `list_all`, with the `client_id` filter), `get`, `update`, `delete` and `usage.get`. `pod_id` is accepted by `domains.create`, `domains.claims.create`, `api_keys.create`, `webhooks.create` and `inboxes.create`; `domains.list`, `api_keys.list`, `webhooks.list` and `inboxes.list` filter by it; the answers of those objects carry `pod_id`; `deliverability.get()` carries `pods`.
- New `agent.wallet`: `get` and `topup`.
- New `templates.ai` (`draft`, `review`), `inboxes.calendar` (`get`, `update`, `list_events`, `create_event`, `get_agenda`, `get_event`, `update_event`, `delete_event`, `list_event_instances`, `respond_to_event`; the writes take `if_match`, sent as `If-Match`) and `inboxes.identity` (`get`, `update`, `authorize`).
- `inboxes.threads.search` takes `mode` (`"text"`, `"semantic"`, `"hybrid"`); `Inbox` and `UpdateInboxRequest` carry `semantic_search`.
- README: sections for pods, the calendar, the AI editor and semantic search, and the test addresses; each example is run by `tests/test_readme.py`.
- Tests: the operation count (266) and the cursor-list count (38) follow the snapshot; a 412 is a plain `BillionSendError`, like 402, 410 and 413.

## 0.5.0 (2026-11-29)

The OpenAPI snapshot follows the published document (243 operations, up from 193). Nothing was removed.

- New resources `billing` (`get`, `plans.list`, `plan.change`, `overage.set`, `addons.set`, `subscription.cancel` and `.resume`, `portal.create`, `invoices.list` with `invoices.list_all`), `team` (`get`, `update`, `members.list` / `.update` / `.remove`, `invitations.list` / `.create` / `.revoke` / `.send_again`), `notifications` (`get`, `preferences.set`, `addresses.add` / `.send_again` / `.remove`) and `exports` (`create`, `get`); `agent.billing` (`get`, `subscribe`, `pay_invoice`, `cancel`) for an unclaimed account; `subscribe` and `pay_invoice` answer 200, or 202 while the payment is pending.
- `broadcasts.pause`, `.resume`, `.unschedule` and `.test`; `templates.versions.restore(id, version)` (`version` is an `int`: path parameters are typed from the document now); `domains.connect(id)`, `domains.forge.enable(id, params=None)` and `domains.verify(id, params=None)` (an optional body, `scope`); `webhooks.test(id)`; `contacts.unreachable.remove()`; `events.inbox.replay(id)` and `.replay_dead()`; `automations.runs.retry(id, run_id)` and `.retry_failed(id, params=None)`.
- Inboxes: `forward_addresses` (`list`, `create`, `send_confirmation`, `delete`), `filters.set`, `webhook.set`, `threads.assign` and `messages.import_(inbox_id, message, received_at=..., thread_key=None, read=None)`, which writes one historic message into an inbox. `message` is the request body as `message/rfc822` (`bytes` or `str`); the same bytes sent again answer `duplicate`, so the request is repeated after a 5xx or a dropped connection. The method is `import_` because `import` is a Python keyword.
- `billing.invoices.list` is a cursor list that only walks forward (`limit`, `after`): `invoices.list_all` takes no `before`. The generator makes an iterator for every list that takes `after` and answers `has_more`.
- `emails.receiving.list` takes `start_date` and `end_date`. `Inbox` and `UpdateInboxRequest` carry `signature` and `deactivate_at`; `GetAutomationRunResponse` carries `status_reason`; `UsageResponse` carries `receiving`. A response made of several objects joined with `allOf` (`CreatedTeamInvitation`) is one `TypedDict` with all their fields, not `Any`.
- Tests: the operation count (243) and the cursor-list count (37) follow the snapshot; the contract mock accepts a `message/rfc822` body and checks an integer path parameter as an integer.
- The snapshot also follows the API's tax and deep-verification billing: `POST /agent/billing/plan` can answer 422 `tax_location_unknown`, the estimate of a verification answers `payment_due`, and `POST /verifications` can answer 403 `verification_payment_due`.

## 0.4.0 (2026-11-28)

The OpenAPI snapshot follows the published document (193 operations, up from 186).

- New resource `broadcast_groups` for one message sent from several of the team's sending domains, one broadcast per domain: `create`, `list` (and `list_all`), `get`, `update`, `remove`, `send` (the body is optional, as on `broadcasts.send`) and `cancel`. A group takes `domain_ids` (2 to 20 verified domains), `from_name` and `from_local_part` (each domain completes the address), `reassign_domain_ids` (domains left out of the send whose contacts move to one of `domain_ids`), `segment_id`, `topic_id`, the dormant-contact switches, and `send: True` with an optional `scheduled_at` to send at once; it answers `status`, `sent_count`, `total_count`, `finishes_at` and its `broadcasts`. A broadcast that belongs to a group answers `group_id`, and changing, sending or deleting it on its own is refused with 422 `grouped_broadcast`.
- `automations.stop(id, {"cancel_runs": True})` also cancels the runs already going; without a body the runs finish, as before. The call can answer 400 for malformed JSON and 422 for a bad body now.
- `topics.list` and `contacts.topics.list` are cursor lists now, newest first: they take `limit`, `after` and `before`, and `topics.list_all` and `contacts.topics.list_all` iterate them.
- `broadcasts.create` and `broadcasts.update` accept `audience_id` as an alias of `segment_id` (both with different values answer 422); `broadcasts.get` and `broadcasts.list` answer it next to `segment_id`.
- `emails.get` answers `topic_id` and `tags`; `emails.list` answers `message_id` and `topic_id` on every item. `emails.delete` answers `409 email_recently_sent` for an email that went out less than 7 days ago.
- `domains.create` and `domains.claims.create` follow the regions the deployment serves now (`us-east-2`, `ap-southeast-1`, `eu-west-3`); `custom_return_path` is a label of at most 48 characters; `tls` is not supported (422). A domain's answer says its region is chosen when the domain is added.
- `broadcasts.update`, `.send` and `.delete` answer 422 for a broadcast of a group.
- Tests: every new method through the sync and the async client (request shape, optional bodies, cursors), the cursor-list count and the operation count (193) follow the snapshot.

## 0.3.1 (2026-11-26)

The OpenAPI snapshot follows the published document (186 operations, as before).

- Suppressions carry a `note`, why the entry is blocked: `suppressions.create` and `suppressions.batch.add` take one (1 to 500 characters, stored on the rows the request creates; an entry that already exists keeps its own), and every entry answers it (`str | None`, `None` on an entry SES wrote).
- `domains.get(id)` answers `sending_limits` (`GetDomainResponseSendingLimits`), the broadcast limit the domain's registrable name is under (read-only, only on this call): `mode` (`warming`, `limited`, `unlimited`, `exempt` or `trusted`), `warmup_day`, `warmup_ends_on`, the running window (`window_started_at`, `cap`, `used`), the growth multiplier `g` with the warnings holding it (`g_reasons`), the deliveries it grows from (`t`, `b`), the recipients waiting for the next window (`parked`, `next_window_at`) and `hard_indicators` (`delivery`, `content_review`, `providers_in_backoff`). Only broadcasts are limited; API, SMTP and automation mail never are.
- Docstrings follow the published descriptions: a recipient's opt-out from a domain is permanent and covers transactional mail too unless the domain turned on `send_transactional_to_unsubscribed`; a broadcast body without the unsubscribe placeholder gets a default unsubscribe link when it is sent.

## 0.3.0 (2026-11-20)

The OpenAPI snapshot follows the published document (186 operations). New resource `brand`, logo uploads for domains, and new fields.

- New: `brand.get()`, `brand.update(...)` (`accent_color`, `font`, `company_address`, `powered_by`, `show_topics`; `None` clears a field), `brand.logo.upload({"file": ...})`, `brand.logo.delete()`. The team's brand defaults for the hosted unsubscribe pages; `Brand` carries the read-only `powered_by_locked` and `branding_locked`. Writing needs a key made by an owner or admin; a domain-scoped key gets 403 `restricted_api_key`.
- New: `domains.unsubscribe_page.logo.upload(id, {"file": ...})` and `domains.unsubscribe_page.logo.delete(id)`.
- A logo upload is a multipart `PUT` with the field `file` (PNG, JPEG or WebP, at most 2 MiB; 404 when the deployment has no logo storage, 422 for a wrong format or size). The file is `bytes`, a binary file object or a `(file name, content[, content type])` tuple. An open file now keeps its own file name in the form (it was sent as `file`); the content type follows from the name.
- A multipart upload is no longer repeated after a 5xx or a lost connection, whatever its method (a `PUT` upload was repeated before; a file object cannot be replayed). A 429 still repeats it.
- Domains: `unsubscribe_page` gains `support_url` and `powered_by` (writable with `domains.update`; `None` clears the link or follows the team's default) and the read-only `powered_by_effective`; `logo_url` is `None` when no logo storage is configured.
- Broadcasts: `dormant_check` and `include_dormant` (booleans, optional on `create` and `update`, always present on `get`) switch the check that sends a "still want these?" email to contacts who stopped opening instead of the broadcast, and whether contacts marked dormant are included.
- Tests: every new method through the sync and the async client (request shape, multipart parts read back from the wire, answers, retries); the README example for brand and logos is run.

## 0.2.2 (2026-11-19)

The OpenAPI snapshot follows the published document (the API's 2026-11-19 release, 180 operations).

- Suppressions can block a whole domain. `suppressions.create({"domain": ...})` and `suppressions.batch.add({"domains": [...]})` (a request needs `emails`, `domains` or both; `email` of `create` is optional too); `suppressions.list(kind="email" | "domain" | "all")` and `list_all(kind=...)` filter by kind (default: single addresses). Entries gain `kind`, `domain` and `removable` (`False` for a bounce or a complaint), and `email` is `None` on a domain entry: code that reads `entry["email"]` must expect `None`. Consumer mailbox providers such as `gmail.com` are refused as domain entries.
- `deliverability.get()` returns `domains`: each sending domain's own standing (`domain_id`, `domain`, `status`, `tier`, `paused_by`, the rates and counts, `pause_margin`, typed as `DomainDeliverability`).
- New API error: 403 `domain_sending_paused` (one sending domain is paused; a paused team is still `sending_paused`). Both raise `PermissionDeniedError`.
- `domains.create` defaults `custom_return_path` to `bounce` (it was `send`), and `domains.update` with `custom_return_path` is refused with 422: it is fixed when the domain is added.
- Webhooks: `deliverability.warning` and `deliverability.paused` payloads carry `scope` (`"team"` or `"domain"`) and `domain`; deliveries come from a fixed IP with a fixed `User-Agent` (see the README's webhook section).
- Tests: every case above through the sync and the async client against the snapshot; the live suite's mail guard also refuses a recipient on a domain the run suppressed.

## 0.2.1 (2026-11-19)

The OpenAPI snapshot follows the published document again (the API's 2026-11-19 release). No method or type signature changes.

- 403 `restricted_api_key` is declared on every operation a restricted key can be refused on (103 operations gained a 403 response, 74 had the refused action appended to its description); only the public `POST /agent/signup` has none. The contract tests check it for both clients.
- `emails.receiving.list(inbox_id=...)` takes an inbox ID or the inbox's email address, as the `/inboxes/{inbox_id}` paths do. An unknown address, or one of another team, answers 404; a malformed one 422. A test holds the request shape for both forms.
- API behaviour, not an SDK change: any path ending in `/` answers 404 `not_found` instead of 401 `missing_api_key`. The SDK still refuses an empty path parameter before sending.

## 0.2.0 (2026-11-19)

The OpenAPI snapshot is now the published document (https://billionsend.com/docs/api.openapi.json); the SDK had been built against an older one, so `usage.get()` and a number of newer calls did not match the API. Every operation of the published API (180) is covered.

- New operations: automations (`automations.create`, `list`, `get`, `update`, `remove`, `validate`, `duplicate`, `simulate`, `stop`, `metrics`; `automations.runs.list`, `get`, `cancel`), custom events (`events.create`, `list`, `get`, `update`, `remove`, `send`), contact imports (`contacts.imports.create` as a multipart CSV upload, `list`, `get`), `contacts.segments.list`, domain claims (`domains.claims.create`, `get`, `verify`), `emails.share` and `unshare`, `emails.attachments.list` and `get`, `emails.metrics.clients`, `countries` and `links` (`client.emails.metrics(...)` stays callable), `broadcasts.recipients` and `clicked_links`, `logs.list` and `get`, `oauth_grants.list` and `revoke`, `webhooks.events.list`, `get`, `replay` and `events.attempts.list`, `webhooks.rotate_signing_secret`, `api_keys.update` and `inboxes.agent.update`.
- Removed: `unsubscribes.delete` (a recipient's opt-out can no longer be deleted through the API) and `webhooks.rotate` (replaced by `webhooks.rotate_signing_secret`).
- `usage.get()` returns the new shape (`emails.daily`, `emails.monthly`, `contacts`, `segments`, `broadcasts`, `domains`, `inboxes`, `rate_limit`, …) instead of the old `plan` / `limits` / `today` / `period` shape.
- The request and response types of 26 schemas follow the published document (contacts, domains, broadcasts, webhooks, templates, inboxes and more).
- Multipart request bodies: a binary field (`FileUpload`) takes `bytes`, a binary file object or a `(file name, content[, content type])` tuple, and a JSON field (`JsonText`, such as `column_map` of a contact import) takes a `dict` or `list` (encoded by the SDK) or a `str` (sent as it is).
- `scripts/sync_openapi.py --check` fails when the snapshot differs from the published document; CI runs it on every push and pull request and once a day.
- An empty path parameter (`client.emails.get("")`) raises `ValueError` before any request. It used to send `GET /emails/`, which the API answers with 401 `missing_api_key` even for a valid key, so the error sent you to check the key instead of the empty id.
- Event streams: an `id:` line only counts once its block is complete (so a block cut off midway never skips an event), and the position follows an id sent without data as soon as it is read, so a connection that drops before the first event, or between two, resumes from the server's own starting position and loses nothing; a stream's read timeout never waits forever (an `httpx.Timeout` with `read=None` gets the one-minute idle limit), so a connection that went silent is reconnected.
- A success with no body (a 204, or an empty 200) returns `None` instead of raising `application_error`; a body that cannot be decoded (a broken gzip) raises `APIConnectionError` and is retried like a lost answer, instead of leaking `httpx.DecodingError`.
- Without an API key, the call raises `AuthenticationError` (`name` `"missing_api_key"`, no `status_code`, nothing sent), not the base `BillionSendError`.
- An API key with surrounding whitespace (a trailing newline from a file or `.env`) is trimmed before it goes into the header, a key of only whitespace counts as none (`AuthenticationError`), and a control character inside a key raises `ValueError` instead of reaching the header.
- A path parameter of `.` or `..` raises `ValueError` before any request, like an empty one (a URL folds them away and the request would go to another route).
- `verify_webhook` accepts a secret and headers with surrounding whitespace (a secret read from a file ends in a newline) and a signature list separated by any whitespace; a file name with a line break in an upload becomes `%0D` / `%0A` instead of ending its header line.
- The README's agent example no longer fails with a `KeyError` when the inbox it watches is deleted or expires: those events reach every stream whatever `types=` asks for.
- A 429 is retried for every method, and waits as its `Retry-After` says (seconds or an HTTP date; more than 60 seconds raises at once, none means the usual backoff): the API answers it before it writes anything. It used to fail at once for a POST, PATCH or DELETE without an idempotency key. 5xx and lost connections are still retried only for safe methods and keyed requests.
- A header value with a non-ASCII or control character (`Idempotency-Key: welcome/订单-1`, a line break inside a key) raises `BillionSendError` (`name` `"invalid_header"`, the message names the header and never its value) before any request, and is not retried, instead of surfacing as a connection error and retrying a keyed send.
- Tests: every operation is checked through the sync and the async client against the published schemas (formats included) for its request, its answers and each documented error; every Python example of the README is run; CI fails when line or branch coverage of the hand-written runtime is under 95 % or a generated method is never called; `e2e/` is a live suite (never run by CI) that checks every real answer against the published document.

## 0.1.1 (2026-11-17)

- Cursor iterators (`list_all`, `search_all`) raise `BillionSendError` (`application_error`, no status) "The list page has no data array" for a page without a `data` array, instead of a `KeyError`; a page with `has_more` whose edge item (the last one forward, the first one backward) has no non-empty string `id` hands out its items, then raises "The last (first) item of the list page has no id to continue from", instead of paging from a wrong cursor.
- Event streams: a reconnect refused with a `retry-after` (a 429 for the stream cap, a 5xx) waits as it asks, in full up to a minute (it was cut to 30 seconds and read only on a 429); one asking for more than a minute raises that error at once.
- `APIError` (5xx) carries `retry_after`, like `RateLimitError`.

## 0.1.0 (2026-11-17)

First release of the BillionSend Python SDK.

- `BillionSend` and `AsyncBillionSend` clients covering every operation of the BillionSend API (136), named after each operation's `operationId` and grouped into resources: emails (with receiving, attachments and their extracted text), domains, API keys, contacts, audiences, contact properties, segments, topics, broadcasts, templates, webhooks, suppressions, unsubscribes, verifications, usage, deliverability, inboxes (agent and safety settings, labels, threads, quarantine, codes, drafts, event streams) and agent signup.
- Request parameters and responses typed as `TypedDict`s generated from the OpenAPI document; mypy strict clean, `py.typed` included.
- Errors raised as `BillionSendError` subclasses carrying `status_code`, `name`, `message` and `request_id` (the API's `x-request-id`).
- Sending methods always send an `Idempotency-Key`: the caller's, or a UUID made up for the call and shared by its retries.
- Retries for requests safe to repeat (GET, PUT, DELETE and keyed requests) on 429, 5xx, failures without an answer and 409 `concurrent_idempotent_requests`, honouring `Retry-After` up to 60 seconds, else exponential backoff with jitter.
- Server-sent event streams (sync and async iterators) yielding typed `InboxStreamEvent` and `StreamGapEvent` objects, resuming with `Last-Event-ID` after the server closes them or the connection drops.
- `*_all` iterators that page through every cursor list.
- `verify_webhook` checks a webhook delivery's signature and timestamp and returns the parsed event.
