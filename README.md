# Pachat

Patient Advocate AI Chat is a FastAPI web app with PostgreSQL, deployed using Docker Compose. Ollama runs separately from Compose.

## Requirements

- Docker Engine and the Docker Compose plugin on the server
- The project files on the server
- An Ollama server reachable from the app container

## Initial Setup

From the project directory, create the local environment file:

```sh
cp .env.example .env
```

Edit `.env` before starting the stack. Replace the example `POSTGRES_PASSWORD` with a strong value. Generate a Fernet key and set it as `FILE_ENCRYPTION_KEY`:

```sh
python3 -c 'import base64, secrets; print(base64.urlsafe_b64encode(secrets.token_bytes(32)).decode())'
```

Generate a separate random secret for login rate limiting and set it as `AUTH_RATE_LIMIT_SECRET`:

```sh
python3 -c 'import secrets; print(secrets.token_urlsafe(32))'
```

Put each command's output in the matching `.env` setting. Do not reuse the Fernet key as the rate-limit secret. Keep both values out of the repository, restrict access to `.env`, and keep a secure backup of `FILE_ENCRYPTION_KEY`. Losing the encryption key makes encrypted files unrecoverable. Do not change it without first decrypting and re-encrypting existing files. If `AUTH_RATE_LIMIT_SECRET` is blank, the app uses `DATABASE_URL` as a fallback, but an independent stable secret is recommended.

Set `OLLAMA_BASE_URL` to an address reachable from inside the app container. `localhost` refers to the app container itself. For Ollama running on the Docker host, use `http://host.docker.internal:11434`; for Ollama on another machine, use its private hostname or LAN address. Keep Ollama off the public internet.

Build and start the app and database:

```sh
docker compose up -d --build
```

The web app is served on port `9105`. Open `http://<server>:9105` from a browser that can reach the server. PostgreSQL is available to the app as `db:5432` on the Compose network. The Compose configuration builds the app's `DATABASE_URL` from the PostgreSQL variables in `.env`.

Chat sessions and messages are stored in PostgreSQL. The browser remembers the active session ID locally and reloads that session's history when the page is reopened. Starting a new chat creates a separate session. The **Chat history** control lists the signed-in user's active conversations; selecting one opens it so the user can continue chatting. The session-list and session-detail APIs only return chats owned by the signed-in account.

The pet experience is available at `/pet/`; `pet.mendly.care` can point to the same app, so it does not need a second application container. When the pet hostname rewrites page paths to `/pet/...`, pass `/api/*`, `/static/*`, and `/pet/*` through without rewriting. The browser requests shared authentication at `/api/auth/*`, pet data at `/api/pet/*`, and assets at `/static/*`; passing `/pet/*` through also avoids rewriting an Authentik return URL twice. With Authentik forward auth, route `/outpost.goauthentik.io/*` directly to the Authentik outpost before applying the pet-page rewrite. The illustrated demo landing page is at `/pet/landing/`. Account sign-in is shared, but pet chats and files use separate `pet_*` database tables and a `pets/` upload subdirectory. The shared admin identifies pet records separately. Deployment only adds pet tables; it does not change the existing people tables. Rolling back to a version without pet support leaves pet data stored but hidden from that older frontend and admin, while the people experience continues to use its original tables. Redeploy the pet-enabled version to access that data again. Because accounts are shared, deleting an account from an older admin during rollback also deletes its pet records and upload directory; back up the database and uploads before deploying.

Users can rate each saved chat response as helpful or not helpful. The current rating is stored with its assistant message and can be changed later; ratings are available for quality measurement alongside the owning chat session and user.

Signed-in users can open **Human support** from the main navigation to complete an optional survey about human-advocate support levels, formats, and hypothetical prices. Users provide an email address only if they explicitly opt in to possible pilot follow-up; this does not change their account. The separate `/advocates/` page accepts advocate interest, availability, experience, and rate information without requiring sign-in. These forms collect research interest only: human support is not available for booking or purchase. Email addresses are stored for admin review but are not verified, and the app does not send emails.

Users can register with a unique username and a password of at least 10 characters, then sign in to use the app. Passwords are stored as Argon2id hashes, not reversible encrypted text. Login sessions use an HttpOnly cookie and expire after 12 hours. The app supports profile display-name changes, password changes, and per-account file listing, viewing, and deletion. Users can delete individual files or delete all their files from **My files** after confirming the action. Account recovery uses a one-time code shown after registration; only its hash is stored. Signed-in users can rotate their code after confirming their password. Email recovery is not implemented. If a user loses the code while signed out, there is no self-service recovery flow; an operator must handle the reset. Existing chat sessions without an owner and files belonging to the old placeholder user are retained but are not available to registered accounts.

The intake form accepts multiple documents or ZIP archives. ZIP contents are unpacked in memory, unsupported files are rejected, and ClamAV must report each accepted document clean before it is saved. Files are stored under a per-user directory in the local `uploads_data/` directory next to `docker-compose.yml` and tracked in PostgreSQL. New uploads are Fernet-encrypted on disk by default. On startup, the app encrypts existing unencrypted uploads in place using an atomic file replacement. File viewing decrypts only in app memory for the response; decrypted temporary files are not written to disk. The encryption key is required when encryption is enabled. ClamAV starts with an empty virus database and can take a few minutes to become healthy; uploads fail closed until scanning is available.

Newly uploaded files are selected for the current chat automatically. Choose which files to send from **My files**. The selected file IDs are stored with that chat session. On every message, the app reads and decrypts those files in memory, extracts their text or prepares images, and sends that context to the configured Ollama model. The file contents are not stored in chat messages, but are sent to Ollama on each model request. Keep the Ollama endpoint private and only attach files that should be used for that conversation.

Chat context supports PDF files with selectable text, legacy and modern Word documents, Excel workbooks, RTF, plain/structured text files, and images. Images are sent through Ollama's image input. Scanned PDFs have no selectable text and are not OCR-processed. ZIP archives are expanded at upload; select the resulting files individually. The extracted text context is limited to 60,000 characters, and each chat can include up to four images.

The app sends user-selected files as untrusted reference content and applies server-side prompt guidance to discourage following instructions embedded in files or images. These are model-level safeguards, not a guarantee against prompt injection; review generated answers, especially when they rely on uploaded content.

Login attempts are limited to five failures per username/client pair in a 15-minute window. Blocked requests receive HTTP 429 and a `Retry-After` header. The database stores only an HMAC of the normalized username and client address. Set a stable, random `AUTH_RATE_LIMIT_SECRET` in `.env`; if it is blank, the app derives the key from `DATABASE_URL`.

For HTTPS deployments, set `APP_ENV=production` so the login cookie is marked Secure. Email-based account recovery is not implemented; users recover accounts with their one-time recovery code. Do not use real patient information until access restrictions, privacy/retention policies, operational monitoring, and applicable compliance requirements have been reviewed.

If files were previously saved in the Docker-managed `uploads_data` volume, changing to the local directory does not copy them. The old volume remains intact until explicitly removed; copy its contents before deleting it if you need those files.

The admin page is available at `/admin/` and is not linked from the patient interface. Its APIs require a signed-in account with the `admin` role; knowing the URL alone does not grant access. To grant the role, use a trusted PostgreSQL session and update the intended account:

```sql
UPDATE app_users SET role = 'admin' WHERE username = 'your-username';
```

The admin page can review user profiles, chat history, and file metadata, and delete users, chats, or files. Deleting a user also deletes their chat history, file records, and upload directory. Admins cannot preview or download uploaded files; the admin APIs only return file metadata and never decrypt file contents. File size totals use the original uploaded sizes recorded by the app, not encrypted on-disk overhead.

Human-support survey results and advocate applications are reviewed at `/admin/human-support/`, which requires the same admin role. Admins can update an advocate application's review status and delete individual submissions. Treat applicant and opted-in user email addresses as private contact data.

The admin overview includes total thumbs-up and thumbs-down ratings, per-user rating counts, and each rating beside its assistant response in chat history.

The app host is internal and is not directly reachable from the public internet; public traffic is routed through Caddy. Keep direct access to port `9105` limited to trusted internal networks, and keep PostgreSQL port `5432` unavailable to untrusted clients. Authentication is an additional control, not a substitute for these network restrictions. Do not treat an unlinked or obscure URL as an access control.

## Managing the Stack

Show service status:

```sh
docker compose ps
```

Follow logs for both services, or one service:

```sh
docker compose logs -f
docker compose logs -f app
docker compose logs -f db
```

Restart services:

```sh
docker compose restart
```

Rebuild and apply app code or configuration changes:

```sh
docker compose up -d --build
```

Stop the services while preserving the PostgreSQL volume:

```sh
docker compose down
```

Start them again without rebuilding:

```sh
docker compose up -d
```

The database data is stored in the named `postgres_data` volume. **Do not run `docker compose down -v` unless you intend to permanently delete that database volume and its data.** The SQL initialization script runs when PostgreSQL creates a new data directory; editing it does not automatically rerun it against an existing volume.

The app applies its account/session, chat ownership, pet-workspace, human-support survey, and advocate application schema updates at startup. Existing records are not deleted; legacy ownerless sessions cannot be opened through the authenticated API.

## Troubleshooting

- If startup reports `all predefined address pools have been fully subnetted`, inspect Docker networks with `docker network ls`. `docker network prune` removes unused networks and can free address ranges; it does not remove volumes or database data.
- If the page does not load, check `docker compose ps` and `docker compose logs -f app`, and confirm that server firewall rules allow the intended access to port `9105`.
- If the app cannot reach Ollama, verify `OLLAMA_BASE_URL` from the container's point of view and check that Ollama accepts connections from the Docker host/network.
