# TrustDesk API Contracts

Base URL in local development:

```text
http://127.0.0.1:8000
```

Interactive documentation is also available at `/docs` (Swagger UI) and `/redoc`.

## Authentication and tenancy

- Public endpoints: `GET /health`, `POST /api/v1/auth/register`, and `POST /api/v1/auth/token`.
- Every other endpoint requires `Authorization: Bearer <access_token>`.
- The token selects both the user and tenant. Data is tenant-scoped.
- Request and response bodies use `application/json` unless otherwise stated.
- UUID values must use canonical UUID string form.
- Validation or application failures return:

```json
{
  "detail": "Human-readable error description"
}
```

Example header:

```text
Authorization: Bearer eyJhbGciOiJIUzI1NiJ9.example
```

## Health

### `GET /health`

Checks whether the service is running.

- **Authentication:** Not required
- **Path variables:** None
- **Query parameters:** None
- **Payload:** None

Example:

```bash
curl http://127.0.0.1:8000/health
```

Success `200`:

```json
{
  "status": "healthy",
  "service": "trustdesk"
}
```

## Authentication

### `POST /api/v1/auth/register`

Creates a user, tenant, and initial tenant membership. Fails with `409` if the email or tenant setup conflicts.

Required JSON payload:

| Field | Type | Rules |
| --- | --- | --- |
| `email` | string | Valid email address |
| `password` | string | 8-128 characters |
| `full_name` | string | 2-255 characters |
| `tenant_name` | string | 2-255 characters |

Example:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{
    "email": "agent@example.com",
    "password": "change-me-123",
    "full_name": "Support Agent",
    "tenant_name": "Example Support"
  }'
```

Success `201`:

```json
{
  "user": {
    "id": "11111111-1111-4111-8111-111111111111",
    "email": "agent@example.com",
    "full_name": "Support Agent"
  },
  "tenant_id": "22222222-2222-4222-8222-222222222222",
  "tenant_name": "Example Support",
  "role": "owner"
}
```

Failures: `409` registration conflict, `422` invalid payload.

### `POST /api/v1/auth/token`

Authenticates a user and returns a bearer access token.

Required JSON payload:

| Field | Type | Rules |
| --- | --- | --- |
| `email` | string | Valid registered email |
| `password` | string | 1-128 characters |

Example:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/auth/token \
  -H "Content-Type: application/json" \
  -d '{
    "email": "agent@example.com",
    "password": "change-me-123"
  }'
```

Success `200`:

```json
{
  "access_token": "<JWT>",
  "token_type": "bearer",
  "expires_in": 3600
}
```

Failures: `401` invalid credentials, `422` invalid payload.

### `GET /api/v1/auth/me`

Returns the authenticated user and current tenant membership.

- **Authentication:** Bearer token
- **Path variables:** None
- **Query parameters:** None
- **Payload:** None

Example:

```bash
curl http://127.0.0.1:8000/api/v1/auth/me \
  -H "Authorization: Bearer $ACCESS_TOKEN"
```

Success `200`:

```json
{
  "user_id": "11111111-1111-4111-8111-111111111111",
  "email": "agent@example.com",
  "full_name": "Support Agent",
  "tenant_id": "22222222-2222-4222-8222-222222222222",
  "tenant_name": "Example Support",
  "role": "owner"
}
```

Failures: `401` missing, invalid, or expired token.

## Customers

### `POST /api/v1/customers`

Creates a tenant-scoped customer.

Required JSON payload:

| Field | Type | Rules |
| --- | --- | --- |
| `external_customer_id` | string | 1-255 characters; unique per tenant |
| `name` | string | 1-255 characters |
| `email` | string or null | Optional valid email, maximum 320 characters |

Example:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/customers \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "external_customer_id": "CUST-1001",
    "name": "Jordan Lee",
    "email": "jordan@example.com"
  }'
```

Success `201`:

```json
{
  "customer_id": "33333333-3333-4333-8333-333333333333",
  "external_customer_id": "CUST-1001",
  "name": "Jordan Lee",
  "email": "jordan@example.com"
}
```

Failures: `409` duplicate external customer ID, `422` invalid payload.

### `GET /api/v1/customers`

Lists customers in the current tenant.

| Parameter | Location | Type | Default | Rules |
| --- | --- | --- | --- | --- |
| `limit` | query | integer | `50` | 1-100 |
| `offset` | query | integer | `0` | Greater than or equal to 0 |

Example:

```bash
curl "http://127.0.0.1:8000/api/v1/customers?limit=20&offset=0" \
  -H "Authorization: Bearer $ACCESS_TOKEN"
```

Success `200`: an array of customer objects.

### `GET /api/v1/customers/{customer_id}`

Gets one customer in the current tenant.

- **Path variable:** `customer_id` UUID
- **Query parameters:** None
- **Payload:** None

Example:

```bash
curl http://127.0.0.1:8000/api/v1/customers/33333333-3333-4333-8333-333333333333 \
  -H "Authorization: Bearer $ACCESS_TOKEN"
```

Success `200`: a customer response object. Failure: `404` customer not found.

### `PATCH /api/v1/customers/{customer_id}`

Updates a customer's name and/or email.

- **Path variable:** `customer_id` UUID
- **Optional JSON fields:** `name` (1-255 characters) and `email` (valid email or null)
- `name` cannot be explicitly set to `null`.

Example:

```bash
curl -X PATCH http://127.0.0.1:8000/api/v1/customers/33333333-3333-4333-8333-333333333333 \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Jordan Lee-Smith",
    "email": "jordan.smith@example.com"
  }'
```

Success `200`: updated customer response object. Failure: `404` customer not found.

## Orders

### `POST /api/v1/orders`

Creates an order belonging to an existing customer in the current tenant.

Required JSON payload:

| Field | Type | Rules |
| --- | --- | --- |
| `customer_id` | UUID | Existing customer in the tenant |
| `external_order_id` | string | 1-255 characters; unique per tenant |
| `status` | string | 1-50 characters |

Example:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/orders \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "customer_id": "33333333-3333-4333-8333-333333333333",
    "external_order_id": "ORD-2026-0042",
    "status": "shipped"
  }'
```

Success `201`:

```json
{
  "order_id": "44444444-4444-4444-8444-444444444444",
  "customer_id": "33333333-3333-4333-8333-333333333333",
  "external_order_id": "ORD-2026-0042",
  "status": "shipped",
  "created_at": "2026-12-16T00:48:26.735Z"
}
```

Failures: `404` customer not found, `409` duplicate external order ID.

### `GET /api/v1/orders`

Lists orders in the current tenant.

| Parameter | Location | Type | Default | Rules |
| --- | --- | --- | --- | --- |
| `status` | query | string | none | Optional exact status filter |
| `customer_id` | query | UUID | none | Optional customer filter |
| `limit` | query | integer | `50` | 1-100 |
| `offset` | query | integer | `0` | Greater than or equal to 0 |

Example:

```bash
curl "http://127.0.0.1:8000/api/v1/orders?status=shipped&customer_id=33333333-3333-4333-8333-333333333333&limit=25&offset=0" \
  -H "Authorization: Bearer $ACCESS_TOKEN"
```

Success `200`: an array of order objects.

### `GET /api/v1/orders/{order_id}`

Gets one tenant-scoped order.

- **Path variable:** `order_id` UUID
- **Query parameters:** None
- **Payload:** None

Example:

```bash
curl http://127.0.0.1:8000/api/v1/orders/44444444-4444-4444-8444-444444444444 \
  -H "Authorization: Bearer $ACCESS_TOKEN"
```

Success `200`: an order object. Failure: `404` order not found.

## Tickets

Ticket fields include `ticket_id`, `customer_id`, `order_id`, `channel`, `subject`,
`body`, `created_at`, and `status`.

### `POST /api/v1/tickets`

Creates a support ticket. The optional order must belong to the supplied customer.

Required JSON payload:

| Field | Type | Rules |
| --- | --- | --- |
| `customer_id` | UUID | Existing tenant customer |
| `order_id` | UUID or null | Optional existing order for the customer |
| `channel` | string | 1-50 characters |
| `subject` | string | 1-255 characters |
| `body` | string | Non-empty |

Example:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/tickets \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "customer_id": "33333333-3333-4333-8333-333333333333",
    "order_id": "44444444-4444-4444-8444-444444444444",
    "channel": "email",
    "subject": "Damaged item",
    "body": "The item arrived damaged. Please help with a replacement."
  }'
```

Success `201`: ticket object with a `created` activity. Failures: `404` customer or order mismatch.

### `GET /api/v1/tickets`

Lists tenant-scoped tickets.

| Parameter | Location | Type | Default | Rules |
| --- | --- | --- | --- | --- |
| `status` | query | string | none | Optional exact status filter |
| `customer_id` | query | UUID | none | Optional customer filter |
| `order_id` | query | UUID | none | Optional order filter |
| `channel` | query | string | none | Optional channel filter |
| `limit` | query | integer | `50` | 1-100 |
| `offset` | query | integer | `0` | Greater than or equal to 0 |

Example:

```bash
curl "http://127.0.0.1:8000/api/v1/tickets?status=open&channel=email&limit=25&offset=0" \
  -H "Authorization: Bearer $ACCESS_TOKEN"
```

Success `200`: an array of ticket objects.

### `GET /api/v1/tickets/{ticket_id}`

Gets a ticket.

- **Path variable:** `ticket_id` UUID
- **Query parameters:** None
- **Payload:** None

Example:

```bash
curl http://127.0.0.1:8000/api/v1/tickets/55555555-5555-4555-8555-555555555555 \
  -H "Authorization: Bearer $ACCESS_TOKEN"
```

Success `200`: ticket object. Failure: `404` ticket not found.

### `PATCH /api/v1/tickets/{ticket_id}`

Updates ticket fields and records a ticket activity.

- **Path variable:** `ticket_id` UUID
- Optional JSON fields: `order_id`, `channel`, `subject`, `body`, and `status`.
- `channel`, `subject`, `body`, and `status` cannot be explicitly set to `null`.
- `order_id` may be `null` to remove the association.
- A non-null order must belong to the ticket's customer.

Example:

```bash
curl -X PATCH http://127.0.0.1:8000/api/v1/tickets/55555555-5555-4555-8555-555555555555 \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "status": "in_progress",
    "subject": "Damaged item - replacement requested"
  }'
```

Success `200`: updated ticket object. Failures: `404` ticket or order mismatch.

### `GET /api/v1/tickets/{ticket_id}/history`

Retrieves ordered ticket activities, including creation, updates, status changes, and messages.

- **Path variable:** `ticket_id` UUID
- **Query parameters:** None
- **Payload:** None

Example:

```bash
curl http://127.0.0.1:8000/api/v1/tickets/55555555-5555-4555-8555-555555555555/history \
  -H "Authorization: Bearer $ACCESS_TOKEN"
```

Success `200`: an array of activity objects:

```json
[
  {
    "activity_id": "66666666-6666-4666-8666-666666666666",
    "ticket_id": "55555555-5555-4555-8555-555555555555",
    "activity_type": "message",
    "actor_type": "customer",
    "actor_id": null,
    "content": "The item arrived damaged.",
    "old_status": null,
    "new_status": null,
    "details": null,
    "created_at": "2026-12-16T00:48:26.735Z"
  }
]
```

Failure: `404` ticket not found.

### `POST /api/v1/tickets/{ticket_id}/messages`

Adds a customer or agent message to ticket history.

- **Path variable:** `ticket_id` UUID
- Required JSON fields:

| Field | Type | Rules |
| --- | --- | --- |
| `sender_type` | string | Exactly `customer` or `agent` |
| `sender_id` | UUID or null | Optional; agent defaults to authenticated user |
| `content` | string | Non-empty |

Example:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/tickets/55555555-5555-4555-8555-555555555555/messages \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "sender_type": "customer",
    "sender_id": null,
    "content": "The replacement should be sent to the original address."
  }'
```

Success `201`: created activity object. Failure: `404` ticket not found.

### `POST /api/v1/tickets/{ticket_id}/triage`

Runs synchronous AI triage and persists the latest triage result.

- **Path variable:** `ticket_id` UUID
- **Query parameters:** None
- **Payload:** None

Example:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/tickets/55555555-5555-4555-8555-555555555555/triage \
  -H "Authorization: Bearer $ACCESS_TOKEN"
```

Success `200`: triage response containing:

| Field | Meaning |
| --- | --- |
| `triage_id` | Result UUID |
| `ticket_id` | Ticket UUID |
| `category` | Predicted category enum |
| `intent` | Predicted intent enum |
| `model_priority` | Model-reported priority |
| `priority` | Backend-normalized priority |
| `sentiment` | `positive`, `neutral`, or `negative` |
| `summary` | Ticket summary |
| `escalation_required` | Whether escalation is recommended |
| `escalation_reasons` | Reasons for escalation |
| `model_confidence` | Per-field model confidence from 0 to 1 |
| `evidence_strength` | Grounded-field coverage and coverage fraction |
| `decision_confidence` | Backend-derived `low`, `medium`, or `high` |
| `evidence` | Exact-source excerpts and reasons |
| `model_name`, `model_version`, `prompt_version` | Model and prompt metadata |
| `status` | `succeeded` |
| `created_at` | Result creation timestamp |

Failures: `404` ticket not found, `503` triage unavailable or LLM key missing.

### `GET /api/v1/tickets/{ticket_id}/triage`

Retrieves the latest persisted triage result.

- **Path variable:** `ticket_id` UUID
- **Query parameters:** None
- **Payload:** None

Example:

```bash
curl http://127.0.0.1:8000/api/v1/tickets/55555555-5555-4555-8555-555555555555/triage \
  -H "Authorization: Bearer $ACCESS_TOKEN"
```

Success `200`: triage response object. Failure: `404` triage result not found.

### `POST /api/v1/tickets/{ticket_id}/draft`

Generates an evidence-backed response draft for a ticket.

- **Path variable:** `ticket_id` UUID
- JSON payload fields:

| Field | Type | Default | Rules |
| --- | --- | --- | --- |
| `tone` | enum | `professional` | `professional`, `empathetic`, or `concise` |
| `revision_instructions` | string or null | `null` | Maximum 1000 characters |
| `regeneration_reason` | enum | `agent_requested` | `new_customer_message`, `ticket_context_changed`, `new_knowledge`, `draft_rejected`, or `agent_requested` |

Example:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/tickets/55555555-5555-4555-8555-555555555555/draft \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "tone": "empathetic",
    "revision_instructions": "Offer a replacement and ask for photos of the damage.",
    "regeneration_reason": "new_customer_message"
  }'
```

Success `201`: response draft object. Failures: `404` ticket not found, `503` response generation unavailable or LLM key missing.

### `GET /api/v1/tickets/{ticket_id}/drafts`

Lists response draft summaries for a ticket.

| Parameter | Location | Type | Default | Rules |
| --- | --- | --- | --- | --- |
| `status` | query | enum | none | `draft`, `approved`, `rejected`, or `superseded` |
| `limit` | query | integer | `50` | 1-100 |
| `offset` | query | integer | `0` | Greater than or equal to 0 |

Example:

```bash
curl "http://127.0.0.1:8000/api/v1/tickets/55555555-5555-4555-8555-555555555555/drafts?status=draft&limit=20&offset=0" \
  -H "Authorization: Bearer $ACCESS_TOKEN"
```

Success `200`: an array of:

```json
{
  "draft_id": "77777777-7777-4777-8777-777777777777",
  "ticket_id": "55555555-5555-4555-8555-555555555555",
  "status": "draft",
  "response_status": "ready_for_review",
  "escalation_recommended": false,
  "created_at": "2026-12-16T00:48:26.735Z",
  "updated_at": "2026-12-16T00:48:26.735Z"
}
```

Failures: `404` ticket not found, `422` invalid draft status.

## Response Drafts

### `GET /api/v1/drafts/{draft_id}`

Gets the complete response draft, including edited text, escalation details, and citations.

- **Path variable:** `draft_id` UUID
- **Query parameters:** None
- **Payload:** None

Example:

```bash
curl http://127.0.0.1:8000/api/v1/drafts/77777777-7777-4777-8777-777777777777 \
  -H "Authorization: Bearer $ACCESS_TOKEN"
```

Success `200`: complete draft response object. Failure: `404` draft not found.

The draft response includes `draft_id`, `tenant_id`, `ticket_id`, `triage_id`,
`parent_draft_id`, `status`, `response_status`, `draft_text`,
`edited_draft_text`, `missing_information`, `escalation_recommended`,
`escalation_reasons`, `reasoning_summary`, `citations`, `tone`, model metadata,
approval/rejection fields, and timestamps.

### `POST /api/v1/drafts/{draft_id}/approve`

Approves a draft in `draft` status. No payload fields are required.

- **Path variable:** `draft_id` UUID
- JSON fields:

| Field | Type | Rules |
| --- | --- | --- |
| `edited_draft_text` | string or null | Optional, maximum 12000 characters; cannot be whitespace-only |

Example:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/drafts/77777777-7777-4777-8777-777777777777/approve \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "edited_draft_text": "I am sorry the item arrived damaged. We can arrange a replacement."
  }'
```

Success `200`: updated draft with `status: approved`. Failures: `404` draft not found,
`409` draft is not in `draft` status, `400` edited text is empty.

### `POST /api/v1/drafts/{draft_id}/reject`

Rejects a draft in `draft` status.

- **Path variable:** `draft_id` UUID
- Required JSON fields:

| Field | Type | Rules |
| --- | --- | --- |
| `reason` | string | 1-2000 characters |
| `request_regeneration` | boolean | Optional; defaults to `false` |

Example:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/drafts/77777777-7777-4777-8777-777777777777/reject \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "reason": "The response promises a replacement before confirming inventory.",
    "request_regeneration": true
  }'
```

Success `200`: updated draft with `status: rejected`. Failures: `404` draft not found,
`409` draft is not in `draft` status.

## Knowledge

### `POST /api/v1/knowledge/documents`

Uploads and indexes a knowledge document in the current tenant.

- **Authentication:** Bearer token
- **Path variables:** None
- **Query parameters:** None
- **Content type:** `multipart/form-data`
- **Required form field:** `file`
- Supported file extensions: `.pdf`, `.docx`, and `.txt`.
- Maximum file size: `10 MB` (`10,485,760` bytes).
- Indexing completes before the response is returned. Clients should allow a
  longer timeout for this endpoint than for routine API requests, especially
  on the first upload while the embedding model initializes.

Example:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/knowledge/documents \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -F "file=@./return-policy.pdf"
```

Success `201`:

```json
{
  "id": "88888888-8888-4888-8888-888888888888",
  "tenant_id": "22222222-2222-4222-8222-222222222222",
  "file_name": "return-policy.pdf",
  "file_type": "pdf",
  "file_size": 245760,
  "file_hash": "<SHA-256>",
  "status": "ready",
  "error_message": null,
  "created_at": "2026-12-16T00:48:26.735Z"
}
```

Failures: `400` filename missing or invalid document content, `413` file exceeds 10 MB.

### `POST /api/v1/knowledge/search`

Semantically searches indexed knowledge chunks in the current tenant.

Required JSON payload:

| Field | Type | Rules |
| --- | --- | --- |
| `query` | string | 2-1000 characters |
| `limit` | integer | 1-20; defaults to `5` |

Example:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/knowledge/search \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "What is the damaged item return policy?",
    "limit": 5
  }'
```

Success `200`:

```json
{
  "query": "What is the damaged item return policy?",
  "results": [
    {
      "tenant_id": "22222222-2222-4222-8222-222222222222",
      "document_id": "88888888-8888-4888-8888-888888888888",
      "file_name": "return-policy.pdf",
      "chunk_id": "99999999-9999-4999-8999-999999999999",
      "chunk_index": 3,
      "content": "Damaged items are eligible for replacement within 30 days.",
      "page_number": 2,
      "section_title": "DAMAGED ITEMS",
      "relevance_score": 0.89
    }
  ]
}
```

Failure: `422` invalid query or limit.

## Common schema notes

- ISO 8601 timestamps are returned as JSON datetime strings.
- Response identifiers use names such as `customer_id`, `order_id`, `ticket_id`,
  `draft_id`, and `citation_id`; these are API UUID fields, not database column names.
- Enums are not silently normalized by Pydantic for request fields that declare a
  literal or enum. Send only the documented values.
- `422` is FastAPI's standard validation response for malformed UUIDs, missing
  required fields, or schema constraint violations.
- Unless an endpoint explicitly returns another status, successful operations
  return `200`.
