# WhatsApp Business Platform integration

Production communication uses the official Meta WhatsApp Business Platform. The project does not automate WhatsApp Web, scrape conversations, or depend on a browser session.

## Provider boundary

`WhatsAppProvider` defines webhook verification, signature validation, event parsing, media download, outbound text or interactive messages, read receipts, and delivery-status parsing.

Implementations:

- `MetaCloudWhatsAppProvider`: production adapter for Meta Cloud API;
- `FakeWhatsAppProvider`: deterministic local and automated-test adapter.

The fake adapter is not a replacement for the production integration. It prevents automated tests from sending real messages and makes failure scenarios reproducible.

## Inbound flow

```mermaid
sequenceDiagram
    actor User
    participant Meta
    participant Webhook
    participant DB as PostgreSQL
    participant Worker
    participant Domain

    User->>Meta: Text, audio, or photograph
    Meta->>Webhook: Signed event
    Webhook->>Webhook: Validate signature and replay controls
    Webhook->>DB: Persist raw event by provider message ID
    Webhook-->>Meta: Fast acknowledgement
    Worker->>DB: Claim event
    Worker->>Domain: Identify user, scope, flock, and intent
    Domain->>DB: Persist extraction and conversation state
    Domain-->>User: Structured summary and confirmation options
```

`provider_message_id` provides webhook idempotency. Raw payload, normalized content, extraction, confirmation, delivery state, organization, conversation, and user scope are persisted.

## Supported deterministic inputs

Examples include:

```text
mortalidade hoje 10 aves
ontem morreram 7 no galpão 2
refuguei 8 hoje
peso médio hoje 1036 gramas, pesei 100 aves
estoque de ração inicial 1200 kg
chegou 6 toneladas da ração inicial ontem
preciso de 5 toneladas de ração crescimento amanhã
preciso de ajuda
```

Ambiguous messages never create a confirmed operational record automatically.

## Shared use cases

The WhatsApp channel does not implement separate business rules. After confirmation it calls the same application services used by the PWA for:

- daily records;
- weight measurements;
- feed stock snapshots;
- feed deliveries;
- feed requests;
- occurrences.

## Technician secretary flow

A technician may prepare a message to an authorized farm worker. The platform resolves the recipient, displays the final content, requires confirmation, sends through the official number, and links the communication to the farm, flock, occurrence, visit, or task.

## Security requirements

- validate `X-Hub-Signature-256` with the application secret;
- do not log access tokens or application secrets;
- reject replayed or duplicate events;
- download media only after scope validation;
- store only authorized operational conversations;
- keep credentials in the deployment secret manager;
- use approved message templates when the Meta conversation window requires them.

## Local simulation

Set:

```env
WHATSAPP_PROVIDER=fake
```

The local simulation endpoint can exercise the same parser and domain flow without external traffic. Production must use:

```env
WHATSAPP_PROVIDER=meta
```
