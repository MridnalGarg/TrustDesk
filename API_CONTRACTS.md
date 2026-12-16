# TrustDesk API Contracts

Base URL for local development:

```text
http://127.0.0.1:8000
```

Interactive schemas are available at `/docs` and `/redoc`.

## Authentication

Except `/health`, `/api/v1/auth/register`, and `/api/v1/auth/token`, protected
endpoints require:

```http
Authorization: Bearer <access_token>
```

All data operations are scoped to the tenant contained in the bearer token.

### Register

`POST /api/v1/auth/register`

```json
{
  "email": "agent@example.com",
  "password": "at-least-8-characters",
  "full_name": "Support Agent",
  "tenant_name": "Example Support"
}
```

Success: `201 Created`

```json
{
  "user": {
    "id": "00000000-0000-0000-0000-000000000010",
    "email": "agent@example.com",
    "full_name": "Support Agent"
  },
  "tenant_id": "00000000-0000-0000-0000-000000000011",
  "tenant_name": "Example Support",
  "role": "owner"
}
```

Duplicate registration: `409 Conflict`.

### Login

`POST /api/v1/auth/token`

```json
{
  "email": "agent@example.com",
  "password": "at-least-8-characters"
}
```

Success: `200 OK`

```json
{
  "access_token": "<jwt>",
  "token_type": "bearer",
  "expires_in": 1800
}
```

Invalid credentials: `401 Unauthorized`.

### Current user

`GET /api/v1/auth/me`

Success: `200 OK`

```json
{
  "user_id": "00000000-0000-0000-0000-000000000010",
  "email": "agent@example.com",
  "full_name": "Support Agent",
  "tenant_id": "00000000-0000-0000-0000-000000000011",
  "tenant_name": "Example Support",
  "role": "owner"
}
```

## Health

`GET /health`

```json
{
  "status": "healthy",
  "service": "trustdesk"
}
```

## Customers

### Create customer

`POST /api/v1/customers`

```json
{
  "external_customer_id": "CUST-1001",
  "name": "Alex Morgan",
  "email": "alex@example.com"
}
```

Success: `201 Created`

```json
{
  "customer_id": "00000000-0000-0000-0000-000000000012",
  "external_customer_id": "CUST-1001",
  "name": "Alex Morgan",
  "email": "alex@example.com"
}
```

Duplicate external customer ID in the tenant: `409 Conflict`.

### List customers

`GET /api/v1/customers?limit=50&offset=0`

- `limit`: integer from 1 through 100
- `offset`: integer greater than or equal to 0

Returns `CustomerResponse[]`.

### Get customer

`GET /api/v1/customers/{customer_id}`

Returns `CustomerResponse` or `404`.

### Update customer

`PATCH /api/v1/customers/{customer_id}`

```json
{
  "name": "Alex Morgan Updated",
  "email": "alex.updated@example.com"
}
```

At least one field may be submitted. `name` cannot be `null`; `email` may be
`null` to remove it. Unknown customer: `404`.

## Orders

### Create order

`POST /api/v1/orders`

```json
{
  "customer_id": "00000000-0000-0000-0000-000000000012",
  "external_order_id": "ORD-1001",
  "status": "shipped"
}
```

Success: `201 Created`

```json
{
  "order_id": "00000000-0000-0000-0000-000000000013",
  "customer_id": "00000000-0000-0000-0000-000000000012",
  "external_order_id": "ORD-1001",
  "status": "shipped",
  "created_at": "2026-12-17T01:35:25.515000Z"
}
```

Unknown customer: `404`. Duplicate external order ID in the tenant: `409`.

### List orders

`GET /api/v1/orders?status=shipped&customer_id=<uuid>&limit=50&offset=0`

Optional filters:

- `status`
- `customer_id`
- `limit`: 1 through 100
- `offset`: at least 0

Returns `OrderResponse[]`.

### Get order

`GET /api/v1/orders/{order_id}`

Returns `OrderResponse` or `404`.

## Tickets

### Create ticket

`POST /api/v1/tickets`

```json
{
  "customer_id": "00000000-0000-0000-0000-000000000012",
  "order_id": "00000000-0000-0000-0000-000000000013",
  "channel": "email",
  "subject": "Damaged item",
  "body": "The item arrived damaged."
}
```

`order_id` is optional. Success: `201 Created`

```json
{
  "ticket_id": "00000000-0000-0000-0000-000000000014",
  "customer_id": "00000000-0000-0000-0000-000000000012",
  "order_id": "00000000-0000-0000-0000-000000000013",
  "channel": "email",
  "subject": "Damaged item",
  "body": "The item arrived damaged.",
  "created_at": "2026-12-17T01:35:25.515000Z",
  "status": "open"
}
```

Unknown customer or order: `404`.

### List tickets

`GET /api/v1/tickets?status=open&customer_id=<uuid>&order_id=<uuid>&channel=email&limit=50&offset=0`

Optional filters:

- `status`
- `customer_id`
- `order_id`
- `channel`
- `limit`: 1 through 100
- `offset`: at least 0

Returns `TicketResponse[]`.

### Get ticket

`GET /api/v1/tickets/{ticket_id}`

Returns `TicketResponse` or `404`.

### Update ticket

`PATCH /api/v1/tickets/{ticket_id}`

```json
{
  "order_id": "00000000-0000-0000-0000-000000000013",
  "channel": "chat",
  "subject": "Updated subject",
  "body": "Updated message",
  "status": "pending"
}
```

All fields are optional, but fields supplied explicitly cannot be `null` except
`order_id`, which may be `null`. Updating fields also creates ticket activity.
Unknown ticket: `404`.

### Ticket history

`GET /api/v1/tickets/{ticket_id}/history`

Each activity has this shape:

```json
{
  "activity_id": "00000000-0000-0000-0000-000000000015",
  "ticket_id": "00000000-0000-0000-0000-000000000014",
  "activity_type": "message",
  "actor_type": "agent",
  "actor_id": "00000000-0000-0000-0000-000000000010",
  "content": "We are reviewing this.",
  "old_status": null,
  "new_status": null,
  "details": null,
  "created_at": "2026-12-17T01:35:25.515000Z"
}
```

Unknown ticket: `404`.

### Add ticket message

`POST /api/v1/tickets/{ticket_id}/messages`

```json
{
  "sender_type": "agent",
  "sender_id": "00000000-0000-0000-0000-000000000010",
  "content": "We are reviewing this."
}
```

`sender_type` must be `customer` or `agent`. Success: `201 Created` with
`TicketActivityResponse`. Unknown ticket: `404`.

## Ticket triage

### Run triage

`POST /api/v1/tickets/{ticket_id}/triage`

Runs the configured LLM synchronously and persists the latest successful
result. Success: `200 OK` with `TriageResponse`.

### Get latest triage

`GET /api/v1/tickets/{ticket_id}/triage`

Returns the latest persisted `TriageResponse` or `404` if none exists.

### Triage response

```json
{
  "triage_id": "00000000-0000-0000-0000-000000000016",
  "ticket_id": "00000000-0000-0000-0000-000000000014",
  "category": "product_issue",
  "intent": "report_damaged_item",
  "model_priority": "medium",
  "priority": "medium",
  "sentiment": "negative",
  "summary": "The customer reports a damaged item.",
  "escalation_required": false,
  "escalation_reasons": [],
  "model_confidence": {
    "category": 0.91,
    "intent": 0.88,
    "priority": 0.76,
    "sentiment": 0.94,
    "overall": 0.86
  },
  "evidence_strength": {
    "method": "grounded_field_coverage",
    "grounded_fields": ["category", "intent", "priority", "sentiment"],
    "coverage": 1.0
  },
  "decision_confidence": "high",
  "evidence": [
    {
      "field": "category",
      "activity_id": null,
      "excerpt": "item arrived damaged",
      "reason": "The text describes a physical product defect."
    }
  ],
  "model_name": "google/gemma-4-26b-a4b-it-20260403",
  "model_version": "google/gemma-4-26b-a4b-it-20260403",
  "prompt_version": "triage-v3",
  "status": "succeeded",
  "created_at": "2026-12-17T01:35:25.515000Z"
}
```

Categories include:

- `order_and_delivery`
- `refund_and_cancellation`
- `payment_and_billing`
- `product_issue`
- `account_and_authentication`
- `technical_support`
- `general_inquiry`
- `other`

Intents include:

- `request_information`
- `track_order`
- `request_return`
- `request_refund`
- `check_refund_status`
- `cancel_order`
- `report_fit_issue`
- `report_damaged_item`
- `report_problem`
- `change_account_details`
- `raise_complaint`
- `unknown`

Priority values are `low`, `medium`, `high`, and `urgent`. Sentiment values are
`positive`, `neutral`, and `negative`. Decision confidence values are `low`,
`medium`, and `high`.

Confidence semantics:

- `model_confidence` contains model-reported values.
- `evidence_strength.coverage` is the fraction of category, intent, priority,
  and sentiment supported by exact source excerpts. It is coverage, not a
  probability.
- `decision_confidence` is derived by the backend from model confidence and
  evidence coverage.

Triage errors:

- `404`: ticket not found or no latest triage result
- `503`: missing LLM API key or provider/timeout failure

When `LLM_API_KEY` is missing, the API returns an explicit
`LLM_API_KEY is not configured` message.

## Knowledge

### Upload a document

`POST /api/v1/knowledge/documents`

Content type: `multipart/form-data`

```text
file=<PDF, DOCX, or TXT file>
```

Maximum file size: 10 MB.

Success: `201 Created`

```json
{
  "id": "00000000-0000-0000-0000-000000000017",
  "tenant_id": "00000000-0000-0000-0000-000000000011",
  "file_name": "returns-policy.pdf",
  "file_type": "pdf",
  "file_size": 248192,
  "file_hash": "<sha256>",
  "status": "ready",
  "error_message": null,
  "created_at": "2026-12-17T01:35:25.515000Z"
}
```

Document status may be `uploaded`, `processing`, `ready`, or `failed`. The
initial processing implementation returns a result after extraction and
embedding. Upload errors include:

- `400`: invalid or unsupported document content
- `413`: file larger than 10 MB
- `401`: missing or invalid bearer token

PowerShell example:

```powershell
curl.exe -X POST "http://127.0.0.1:8000/api/v1/knowledge/documents" `
  -H "Authorization: Bearer <jwt>" `
  -F "file=@returns-policy.pdf"
```

### Search knowledge

`POST /api/v1/knowledge/search`

```json
{
  "query": "How many days can I return an item?",
  "limit": 5
}
```

- `query`: 2 through 1000 characters
- `limit`: 1 through 20

Success: `200 OK`

```json
{
  "query": "How many days can I return an item?",
  "results": [
    {
      "tenant_id": "00000000-0000-0000-0000-000000000011",
      "document_id": "00000000-0000-0000-0000-000000000017",
      "file_name": "returns-policy.pdf",
      "chunk_id": "00000000-0000-0000-0000-000000000018",
      "chunk_index": 0,
      "content": "Items may be returned within 30 days.",
      "page_number": 2,
      "section_title": "RETURNS",
      "relevance_score": 0.84
    }
  ]
}
```

Search only considers chunks belonging to the current tenant.

## Common error format

FastAPI validation and HTTP errors generally use this shape:

```json
{
  "detail": "Human-readable error"
}
```

Request validation can return a list of Pydantic-style validation objects under
`detail` instead.
