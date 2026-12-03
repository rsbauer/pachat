# Mendly Demo: Self-Hosted Architecture

This overview combines the self-hosted deployment described for the demo with the behavior implemented in this repository. The deployment details for the cable modem, router, Raspberry Pi, Caddy, Authentik, and mini PC are provided by the project owner; their configuration is not stored here.

The deployed site is referred to as **Mendly** below. The application code in this repository identifies itself as **Pachat**.

## Architecture diagram

```mermaid
flowchart LR
Browser["User browser"]

subgraph Home["Home network"]
Modem["Cable modem"]
Router["Router<br/>forwards web traffic"]
subgraph Pi["Raspberry Pi 4"]
Caddy["Caddy<br/>TLS + reverse proxy<br/>host routing + auth check"]
end
Authentik["Authentik<br/>identity provider"]
subgraph MiniPC["Mini PC · x86"]
subgraph Compose["Docker Compose"]
App["Mendly web app<br/>FastAPI / Python"]
DB[("PostgreSQL<br/>accounts, chats, messages,<br/>file metadata")]
ClamAV["ClamAV<br/>upload scanning"]
end
Uploads[("Encrypted local uploads<br/>uploads_data/")]
Ollama["Ollama<br/>model runtime"]
Model[("Local AI model")]
end
end

Browser -->|"HTTPS"| Modem
Modem --> Router
Router -->|"Forward web ports"| Caddy
Caddy <-->|"Authentication check / login redirect"| Authentik
Caddy -->|"Authenticated web requests"| App
App <-->|"SQL"| DB
App -->|"Scan uploaded files"| ClamAV
App <-->|"Read/write encrypted files"| Uploads
App -->|"Private HTTP API · /api/chat"| Ollama
Ollama --> Model
App -->|"SSE response stream"| Caddy
Caddy -->|"HTTPS response"| Browser

classDef edge fill:#1f4e79,color:#fff,stroke:#173a5a,stroke-width:2px
classDef app fill:#176b57,color:#fff,stroke:#104c3e,stroke-width:2px
classDef identity fill:#6b3f86,color:#fff,stroke:#4c2b61,stroke-width:2px
classDef data fill:#e9f1f8,color:#183247,stroke:#67829a,stroke-width:1.5px
class Caddy,Router edge
class App,Ollama,ClamAV app
class Authentik identity
class DB,Uploads,Model data
```

Slide-ready version: [architecture.svg](./architecture.svg).

## Request and sign-in paths

1. A user opens Mendly in a browser. The cable modem passes the connection to the router, which forwards web traffic to the Raspberry Pi 4.
2. Caddy on the Pi handles the public web entry point, checks the requested host, and asks Authentik whether the request is authenticated. An unauthenticated user is sent through Authentik's sign-in flow; an authenticated request is reverse-proxied to the Mendly app on the mini PC.
3. This proxy-level sign-in is separate from Mendly's own account system. In the current app, users register and sign in with a Mendly username and password. Those credentials and app sessions are stored/validated by the app using PostgreSQL.
4. The app's current admin APIs check the app account's `admin` role. The requested Authentik-group-based admin management is an additional identity integration, not implemented in this repository. Whether Authentik groups gate the admin URL at Caddy or are mapped to app roles must be defined in the deployment integration.

## Chat and document flow

1. The browser sends chat requests to the Python/FastAPI app through Caddy. The app validates the request and identifies the signed-in app user.
2. The app loads that user's conversation history and saves the new user message in PostgreSQL.
3. If the user selected documents, the app reads their files from local storage, decrypts them in app memory, and extracts supported text or prepares images. Uploads are scanned by ClamAV before being saved; new files are encrypted at rest by default.
4. The app sends conversation context, the configured model name, and selected document context to Ollama over its private HTTP API. Ollama runs the model on the mini PC; it is not intended to be exposed publicly.
5. Ollama streams generated text to the app. FastAPI relays the response to the browser as a server-sent event (SSE) stream and saves the completed assistant response in PostgreSQL.

## Components and trust boundaries

| Component | Role |
| --- | --- |
| Cable modem and router | Bring internet traffic into the home network and forward web traffic to the Pi. |
| Raspberry Pi 4 / Caddy | Public web edge; TLS/reverse proxy, host routing, and the Authentik authentication check. |
| Authentik | External identity provider for the proxy gate. Admin-group integration is a deployment goal and is not wired into this app code. |
| Mini PC / FastAPI app | Serves the UI and API, manages app accounts and authorization, prepares chat/document context, and streams responses. |
| PostgreSQL | Stores app users, app sessions, chats, messages, file metadata, and selected chat-document relationships. |
| ClamAV | Scans accepted uploads before the app persists them. Uploads fail closed when scanning is unavailable. |
| Local upload storage | Holds per-user document files under `uploads_data/`; encryption at rest is enabled by default in the app. |
| Ollama and model | Runs inference locally and exposes the model API only to the app over a private network path. |

The browser reaches the app through Caddy. PostgreSQL, ClamAV, upload storage, and Ollama are backend dependencies; none should be exposed as public web services. The repository's Compose file defines the app, PostgreSQL, pgAdmin, and ClamAV. Ollama is configured as a separate runtime and is not part of that Compose stack.

## Implementation notes

- The app listens on the configured `APP_PORT` (the README documents port `9105`); keep direct access restricted to trusted networks.
- Compose also includes pgAdmin as an operations UI; it is omitted from the diagram for clarity and should not be publicly exposed.
- App login sessions use an HttpOnly cookie. The app stores a hash of the session token in PostgreSQL.
- Admin access in the current repository is based on the app user's database role, not an Authentik group.
- Chat history and messages are stored in PostgreSQL. Uploaded file contents are stored locally, not in the chat message rows.
- Selected document content is included in each relevant model request. Do not select or upload information that should not be sent to the configured Ollama runtime.
- The app's Ollama adapter calls the configured endpoint's `/api/chat` endpoint. Normal chat output is streamed from Ollama, relayed by FastAPI as SSE, then persisted when complete.

## Production cloud recommendation (AWS example)

For a first cloud deployment, I recommend AWS with managed containers and data services, not Kubernetes. This moves the site and inference off the home network while keeping the application portable enough to move providers later.

![Production cloud architecture](./architecture-production.svg)

### Recommended starting architecture

- **Public entry:** Route 53 for DNS, AWS WAF in front of an internet-facing Application Load Balancer (ALB), and an ACM certificate for HTTPS. The ALB forwards only to private application tasks. Do not publish database, file, scanner, or model endpoints.
- **Web/API:** Package FastAPI as a container, publish images to Amazon ECR, and run the service on ECS Fargate across multiple Availability Zones in private subnets. Scale task count based on measured load. The app already streams responses as SSE; test streaming and ALB idle timeouts under real requests before launch. I would not add CloudFront initially unless it provides a clear benefit and SSE behavior is verified.
- **Identity:** Use one app identity system. A practical AWS-native choice is Cognito for user registration and sign-in, with an admin group enforced by the app from verified OIDC claims. Authentik can remain the OIDC provider if keeping it is a requirement, but then it needs a cloud-hosted, backed-up, highly available deployment. Avoid making a user sign in separately to both an edge proxy and the app unless that extra gate is intentional. The current local-password flow and database `admin` role need an explicit migration or federation plan.
- **Database:** Use private Amazon RDS for PostgreSQL with Multi-AZ deployment, encryption, automated backups, and point-in-time recovery. Add RDS Proxy or another connection-pooling approach if task scaling creates too many database connections. The current app applies schema changes at startup; replace that with versioned migrations run once as a deployment step before scaling out multiple app replicas.
- **Documents:** Replace the host-mounted `uploads_data/` directory with a private S3 bucket, encryption with KMS, versioning, and lifecycle/retention rules. A production-friendly scan flow is quarantine upload → S3 event/SQS → isolated ClamAV worker → mark clean and promote/store as available. Keep each file unavailable to chat until its scan succeeds. This requires adding scan status and object-storage support to the app; the current upload flow assumes local disk and synchronous scanning.
- **Model inference:** Pick one of these paths:
  - **Lower operations burden:** Use Amazon Bedrock with a model that passes quality, privacy, and cost evaluation. Add an inference adapter alongside the current Ollama client and keep credentials/service calls on the backend. Bedrock is an alternative model host, not an Ollama-compatible drop-in.
  - **Keep Ollama and model control:** Run Ollama on GPU-backed EC2 instances in private subnets, reachable only by the app. Start with a measured instance size and explicit concurrency limits. A single GPU host is a single point of failure; multiple replicas, model warm-up, health-aware routing, and capacity controls are needed for higher availability and load. GPU capacity can be a large always-on cost.
- **Operations and security:** Use IAM task roles, Secrets Manager, KMS, CloudWatch logs/metrics/alarms, CloudTrail, tested database backups, and a deployment pipeline that builds and scans container images. Keep prompts and uploaded document contents out of logs. Add request limits and per-account throttling.

The SVG shows the Ollama-on-GPU path as the primary self-hosted inference option and Bedrock as an alternative. It is a target design, not a deployment already present in this repository.

### Rollout approach

1. **Cloud baseline:** Move the app to ECS Fargate, PostgreSQL to RDS, uploads to S3, and expose the site through WAF/ALB. Set up OIDC, managed secrets, backups, and monitoring. Start with low, bounded capacity.
2. **Harden and scale:** Add the quarantine/SQS scanning workflow, app and database autoscaling controls, failure alerts, recovery tests, and an operational runbook. Load-test SSE, document uploads, and concurrent model requests.
3. **Choose inference based on evidence:** Begin with Bedrock if its available models and data terms meet requirements. Choose private GPU EC2 with Ollama when model ownership, customization, or other requirements justify the additional cost and operations. Revisit a dedicated inference serving stack only after measuring throughput and latency.

### Sensitive-data and cost gates

This app can process sensitive health-related information. Do not put real patient information or protected health information (PHI) into production until legal/compliance review, access controls, retention and deletion policies, audit requirements, incident response, and vendor terms are approved. If HIPAA applies, obtain the appropriate AWS agreement and verify that every selected service, region, and model/inference provider is eligible and configured for the intended use. The architecture alone does not make the application compliant.

Set budgets and alerts before launch. GPU instances, model inference, database capacity, and network egress can dominate cost. Start with a small footprint, cap concurrent generations and upload sizes, and scale only from observed demand.
