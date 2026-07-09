# API examples

Examples assume a seeded local environment.

```bash
API=http://localhost:8000/api/v1
```

## Authenticate

```bash
TOKENS=$(curl -sS -X POST "$API/auth/login" \
  -H 'Content-Type: application/json' \
  -d '{"email":"technician@example.com","password":"FieldOpsDemo!2026"}')

ACCESS_TOKEN=$(printf '%s' "$TOKENS" | jq -r .access_token)
AUTH="Authorization: Bearer $ACCESS_TOKEN"
```

## Technician command center

```bash
curl -sS "$API/field/dashboard" -H "$AUTH"
```

## Assigned farms and active flocks

```bash
curl -sS "$API/field/farms" -H "$AUTH"
curl -sS "$API/field/flocks?status_filter=ACTIVE" -H "$AUTH"
```

## Flock details and timeline

```bash
curl -sS "$API/field/flocks/<flock-id>" -H "$AUTH"
curl -sS "$API/field/flocks/<flock-id>/timeline" -H "$AUTH"
```

## Record a weight measurement

```bash
curl -sS -X POST "$API/field/flocks/<flock-id>/weights" \
  -H "$AUTH" \
  -H 'Content-Type: application/json' \
  -d '{
    "measurement_date":"2026-07-08",
    "sample_size":100,
    "average_weight_g":1036,
    "method":"manual sample",
    "source":"APP"
  }'
```

## Register a feed stock snapshot

```bash
curl -sS -X POST "$API/field/flocks/<flock-id>/feed/stock" \
  -H "$AUTH" \
  -H 'Content-Type: application/json' \
  -d '{
    "silo_id":"<silo-id>",
    "feed_type_id":"<feed-type-id>",
    "quantity_kg":1200,
    "measurement_method":"visual estimate",
    "quality_status":"ESTIMATED",
    "source":"APP"
  }'
```

## Create a scheduled necropsy

```bash
curl -sS -X POST "$API/field/flocks/<flock-id>/activities" \
  -H "$AUTH" \
  -H 'Content-Type: application/json' \
  -d '{
    "activity_type":"NECROPSY",
    "title":"Scheduled flock assessment",
    "due_at":"2026-07-10T09:00:00-03:00",
    "assigned_user_id":"<technician-id>",
    "required":true
  }'
```

The complete schema is available in the local OpenAPI interface at `http://localhost:8000/docs`.

## Feed operations center

List requests, scheduled deliveries, and latest silo stock:

```bash
curl -sS "$API/feed-center" -H "$AUTH"
```

Filter urgent requests:

```bash
curl -sS "$API/feed-center?urgency=URGENT" -H "$AUTH"
```

Mark a request as received:

```bash
curl -sS -X PATCH "$API/feed-center/requests/<request-id>" \
  -H "$AUTH" \
  -H 'Content-Type: application/json' \
  -d '{
    "status":"RECEIVED",
    "note":"Solicitação recebida para conferência."
  }'
```

Schedule a delivery:

```bash
curl -sS -X POST "$API/feed-center/requests/<request-id>/schedule" \
  -H "$AUTH" \
  -H 'Content-Type: application/json' \
  -d '{
    "scheduled_for":"2026-07-10T13:00:00-03:00",
    "quantity_kg":5000,
    "silo_id":"<silo-id>",
    "source_reference":"programação regional",
    "note":"Entrega confirmada para o período da tarde."
  }'
```

Confirm a delivery and record the resulting silo stock:

```bash
curl -sS -X POST "$API/feed-center/deliveries/<delivery-id>/confirm" \
  -H "$AUTH" \
  -H 'Content-Type: application/json' \
  -d '{
    "delivered_at":"2026-07-10T14:20:00-03:00",
    "received_quantity_kg":4980,
    "stock_after_delivery_kg":6120,
    "measurement_method":"ESTIMATED",
    "note":"Quantidade conferida no recebimento."
  }'
```

Read request or delivery history:

```bash
curl -sS "$API/feed-center/requests/<request-id>/history" -H "$AUTH"
curl -sS "$API/feed-center/deliveries/<delivery-id>/history" -H "$AUTH"
```
