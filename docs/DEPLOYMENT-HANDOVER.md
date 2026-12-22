# Gov Assistant — Deployment & Handover Guide

**Audience:** Server / Infrastructure / IT team  
**Application:** Damascus Government Assistant (Gov Assistant)  
**Knowledge release in repository:** 1.0.0  
**Status:** Handover baseline. Final sizing and production settings must be confirmed on the allocated server.

---

## 1. Purpose

Gov Assistant is an API and embeddable web widget that answers citizens' questions about Damascus Governorate services using a curated knowledge base.

The application retrieves service information; it does not use a generative LLM to compose free-form answers. Ollama is used to create embeddings with BGE-M3. Responses are assembled from the original service records and retrieved sections.

This guide describes the components, server requirements, deployment, configuration, operations, security, backup, updates and acceptance checks.

## 2. Architecture

Request flow:

1. A website or widget sends a question to FastAPI at POST /api/chat.
2. The API normalizes the question and checks the in-process response cache.
3. Exact service-name matches and eligible follow-up questions may use a fast path.
4. Otherwise, the application requests a 1024-dimensional embedding from Ollama using BGE-M3.
5. ChromaDB performs dense vector retrieval. BM25 provides a limited lexical signal to improve candidate ranking.
6. The application checks relevance, grounding and ambiguity.
7. It returns source-grounded service information, a clarification request, or an out-of-scope response.

| Component | Role | Required |
|---|---|---|
| Python 3.11 | Application runtime | Yes |
| FastAPI + Uvicorn | HTTP API and ASGI server | Yes |
| Ollama | Local embedding inference endpoint | Yes |
| BGE-M3 | Embedding model served by Ollama | Yes |
| ChromaDB | Persistent vector index | Yes |
| BM25 in application | Lexical retrieval signal | Yes |
| Nginx or approved reverse proxy | HTTPS termination and public routing | Recommended |
| systemd | Linux process supervision | Recommended |

There is no PostgreSQL or other external SQL database dependency in the current architecture. The knowledge source is a repository file, and the vector index is stored on disk in a versioned Chroma directory.

## 3. Server and infrastructure requirements

### 3.1 Operating system

Recommended target: a supported 64-bit Ubuntu Server LTS release. Another Linux distribution can be used if it supports the required Python, Ollama and service setup.

Windows is suitable for development and testing; production examples below assume Ubuntu/systemd.

### 3.2 CPU, RAM, storage and GPU

Final server sizing must be selected after checking the actual model footprint and benchmarking the allocated host. The following are sizing considerations, not certified minimums:

- CPU: modern 64-bit multi-core CPU. CPU inference is possible but may be slower than GPU inference.
- RAM: reserve memory for the operating system, Python process, ChromaDB and Ollama model runtime. BGE-M3 and the loaded retrieval corpus both consume memory. Measure peak usage under concurrency.
- GPU: optional. If available, confirm Ollama and the installed drivers can use it.
- Disk: SSD recommended. Allow space for application files, Python environment, Ollama model files, ChromaDB, logs, backups and future knowledge releases.
- Network: inbound HTTPS to the reverse proxy. Application and Ollama ports should remain private.

Before final approval, run the application on the proposed server and record idle/peak RAM, CPU, disk use, first-request latency and sustained throughput.

## 4. Software versions

The repository pins these main runtime dependencies in requirements.txt:

| Package | Pinned version |
|---|---:|
| fastapi | 0.115.0 |
| uvicorn | 0.30.6 |
| httpx | 0.29.0 |
| chromadb | 1.5.9 |
| json5 | 0.17.3 |
| python-dotenv | 1.2.3 |
| pydantic | 2.14.4 |

Python 3.11 is the tested CI target. Development dependencies are listed separately in requirements-dev.txt.

Ollama is installed separately from Python packages. Pull and verify the BGE-M3 model:

~~~bash
ollama pull bge-m3
ollama list
~~~

The application defaults to EMBED_MODEL=bge-m3. The knowledge manifest records the model family as bge-m3:latest. The configured model must resolve to the BGE-M3 family and return 1024 dimensions.

## 5. Repository layout and persistent data

| Path | Purpose | Handling |
|---|---|---|
| app/ | FastAPI application and services | Deploy with each application release |
| ingestion/ | Knowledge loading, chunking and embedding code | Deploy with each application release |
| knowledge/services/services-list.js | Authoritative service knowledge source | Back up and version |
| storage/releases/v1.0.0/manifest.json | Release metadata and integrity information | Back up and version |
| storage/releases/v1.0.0/chroma/ | ChromaDB vector index | Persistent; back up |
| static/widget/ | Widget assets | Deploy with application |
| logs/ | Application logs | Retain according to policy |

**Important:** Chroma directories are excluded by .gitignore. A normal Git clone does not contain the built vector index. The deployment package must include the exact Chroma index corresponding to the selected manifest, or the team must build a new index using the controlled process below. Do not start production with a missing, empty or mismatched index.

The current manifest for knowledge release 1.0.0 declares:

- 92 services: 75 electronic and 17 paper
- 701 chunks
- Ollama / BGE-M3, 1024 dimensions
- Chroma collection: services_v1
- Distance metric: cosine
- Index path: storage/releases/v1.0.0/chroma
- Source: knowledge/services/services-list.js

At startup the application validates the release manifest, source SHA-256, provider/model family, dimensions, collection and vector data. The source file, manifest and Chroma index must belong to the same release.

### 5.1 Delivering the knowledge index

**Option A — Transfer the verified existing index (preferred when preserving the tested release):**

1. Stop the application before copying the Chroma directory.
2. Copy the complete storage/releases/v1.0.0/chroma/ directory from the verified build machine to the same relative path on the server.
3. Preserve all files and directory structure; do not copy selected database files only.
4. Transfer over an approved secure channel and verify an archive checksum before and after transfer.
5. Deploy the matching source file and manifest from the same Git revision.
6. Start the application and verify startup and API behaviour.

**Option B — Build the index on the server:**

1. Deploy source code and manifest.
2. Install and start Ollama; pull the required BGE-M3 model.
3. Confirm the target release Chroma path is absent or empty.
4. Run the rebuild command only for a new draft release/path:

~~~bash
python -m scripts.rebuild_index --version 1.0.0
~~~

5. Confirm the command completes and reports the expected service, chunk and vector counts.
6. Run the evaluation suite before promoting or serving that release.

The rebuild script refuses to overwrite a populated Chroma directory and refuses to rebuild a release marked active. Do not delete a populated index to bypass these safeguards. If release 1.0.0 already has a populated index, create a new version with a new release directory and collection instead.

## 6. Deployment procedure (Ubuntu example)

The commands below use /opt/gov-assistant as an example installation directory and govassistant as a dedicated service account. Adapt names and paths to local policy.

### 6.1 Create service account and directory

~~~bash
sudo useradd --system --create-home --home-dir /opt/gov-assistant --shell /usr/sbin/nologin govassistant
sudo mkdir -p /opt/gov-assistant
sudo chown -R govassistant:govassistant /opt/gov-assistant
~~~

### 6.2 Deploy approved source

Obtain the approved release/tag from the project owner. Do not deploy an unreviewed development branch or unapproved knowledge index.

Example:

~~~bash
sudo -u govassistant git clone --branch <approved-branch-or-tag> <repository-url> /opt/gov-assistant
~~~

If the organisation deploys from a packaged artifact, extract the approved artifact into the same directory.

### 6.3 Create Python environment

~~~bash
cd /opt/gov-assistant
sudo -u govassistant python3.11 -m venv .venv
sudo -u govassistant .venv/bin/python -m pip install --upgrade pip
sudo -u govassistant .venv/bin/pip install -r requirements.txt
~~~

Do not install development dependencies on the production host unless needed for a controlled acceptance test.

### 6.4 Install and configure Ollama

Install Ollama using the organisation-approved procedure. Enable and start its service according to the installed package instructions.

~~~bash
sudo systemctl enable --now ollama
ollama pull bge-m3
ollama list
curl http://127.0.0.1:11434/api/tags
~~~

The default application endpoint is http://localhost:11434. Keep Ollama bound to localhost or a protected private interface. Do not expose it directly to the public internet.

If Ollama is hosted on another protected server, use its private HTTPS endpoint and configure the supported Basic Auth username/password. Do not send credentials over plain HTTP across an untrusted network.

### 6.5 Configure environment

Create a protected production environment file:

~~~bash
sudo install -o govassistant -g govassistant -m 600 /dev/null /opt/gov-assistant/.env
sudo -u govassistant nano /opt/gov-assistant/.env
~~~

Start from .env.example. Example production baseline:

~~~env
OLLAMA_URL=http://localhost:11434
OLLAMA_USERNAME=
OLLAMA_PASSWORD=
EMBED_MODEL=bge-m3
EMBEDDING_DIMENSIONS=1024
LLM_TIMEOUT=300

KNOWLEDGE_RELEASE=1.0.0

MAX_DISTANCE=0.55
GROUNDING_DISTANCE=0.40
AMBIGUITY_MARGIN=0.04
SEARCH_K=8

APP_ENV=production
APP_DEBUG=false
MAX_REQUEST_BODY_BYTES=16384
LOG_LEVEL=INFO
ALLOWED_ORIGINS=https://<approved-portal-hostname>
CONTACT_TEXT=يرجى التواصل مع الجهة المختصة في محافظة دمشق للحصول على معلومات إضافية.

CACHE_TTL_SECONDS=3600
CACHE_MAX_ITEMS=2000
RATE_LIMIT_CHAT_PER_MINUTE=30
RATE_LIMIT_READ_PER_MINUTE=120
TRUST_PROXY=false
~~~

Replace the example origin with the exact authorised frontend origin(s). Do not leave a localhost development origin in production unless it is genuinely the production origin.

Do not change retrieval thresholds as part of routine deployment. Change them only after running and reviewing the evaluation set.

Set TRUST_PROXY=true only when the application is behind a trusted reverse proxy that sanitizes/sets the forwarded client IP header as expected. Otherwise leave it false.

### 6.6 Confirm index files

~~~bash
cd /opt/gov-assistant
sudo -u govassistant test -s storage/releases/v1.0.0/manifest.json
sudo -u govassistant test -d storage/releases/v1.0.0/chroma
~~~

Directory existence alone is not sufficient. Application startup validation must confirm the manifest, collection and vectors. Ensure source, manifest and index were delivered together.

### 6.7 Manual smoke test

Run Uvicorn bound to localhost:

~~~bash
cd /opt/gov-assistant
sudo -u govassistant .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
~~~

In another terminal:

~~~bash
curl -i http://127.0.0.1:8000/health

curl -i -X POST http://127.0.0.1:8000/api/chat \
  -H 'Content-Type: application/json' \
  -d '{"message":"وين أقدم طلب براءة ذمة؟"}'
~~~

Expected health response: HTTP 200 with JSON status healthy. Note that /health is a basic process health endpoint; successful application startup also exercises knowledge-index initialization and validation.

Stop the manual process after the smoke test.

## 7. systemd service

Create /etc/systemd/system/gov-assistant.service:

~~~ini
[Unit]
Description=Damascus Government Assistant API
After=network.target ollama.service
Wants=ollama.service

[Service]
Type=simple
User=govassistant
Group=govassistant
WorkingDirectory=/opt/gov-assistant
EnvironmentFile=/opt/gov-assistant/.env
ExecStart=/opt/gov-assistant/.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1
Restart=on-failure
RestartSec=5
TimeoutStopSec=30
NoNewPrivileges=true
PrivateTmp=true

[Install]
WantedBy=multi-user.target
~~~

Enable and inspect:

~~~bash
sudo systemctl daemon-reload
sudo systemctl enable --now gov-assistant
sudo systemctl status gov-assistant
sudo journalctl -u gov-assistant -f
~~~

Start with one worker. Cache and rate limiter are in-process, and multiple workers have independent state. Multi-worker or multi-instance deployment requires a separate design/measurement for shared rate limiting and caching. Do not increase workers without benchmarking.

## 8. Reverse proxy and network

Recommended layout:

~~~text
Public Internet
      |
      | HTTPS :443
      v
Nginx / approved reverse proxy
      |
      | HTTP localhost:8000
      v
Gov Assistant (Uvicorn)
      |
      | HTTP localhost:11434
      v
Ollama + BGE-M3
~~~

- Expose only the reverse proxy's approved HTTPS port.
- Keep Uvicorn port 8000 private/localhost.
- Keep Ollama port 11434 private/localhost or on a protected inference network.
- Configure TLS certificates, renewal and HTTP-to-HTTPS redirection.
- Configure proxy timeouts to accommodate the configured Ollama request timeout and measured inference latency.
- Forward client IP only through a trusted proxy.
- Set CORS origins to the actual frontend origin.
- Do not publish /docs, /redoc or /openapi.json in production; these are disabled when APP_ENV=production.

Exact Nginx virtual host, domain, certificate paths and firewall rules depend on the organisation's network standards and must be supplied by the server team.

## 9. API endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | /health | Basic health response |
| POST | /api/chat | Submit a citizen question |
| GET | /api/services | List available services |
| GET | /api/services/{service_id}/sections/{section} | Retrieve a service section |
| GET | /widget/... | Widget static assets |

Example request:

~~~json
{
  "message": "وين أقدم طلب براءة ذمة؟"
}
~~~

Follow-up request:

~~~json
{
  "message": "قديش الرسوم؟",
  "service_id": 12
}
~~~

The chat response includes fields such as answer, sources, suggestions, service_id, mode and answered. Current modes include direct, clarify and none.

## 10. Security and operational controls

- Keep .env out of Git and restrict it to the service account (typically mode 600).
- Do not place credentials or private information in source control or deployment logs.
- Use HTTPS for public traffic. Keep Ollama private.
- Use an explicit CORS origin allowlist.
- Keep APP_ENV=production and APP_DEBUG=false.
- API request bodies are limited to 16 KiB by default and inputs are validated.
- Default chat rate limit is 30 requests/minute per client IP; read endpoints default to 120/minute. Limits are in-memory and per process, not a shared cluster-wide quota.
- Unanswered question text logging is disabled when APP_ENV=production. Apply log retention and access controls to other logs.
- Apply OS security updates and restrict SSH/admin access.
- Monitor disk: Ollama models, Chroma releases and backups are persistent data.
- Do not expose the Python/Uvicorn development server directly to the internet.

## 11. Backup and restore

Back up these items together:

1. storage/releases/<version>/manifest.json
2. The corresponding storage/releases/<version>/chroma/ directory
3. The matching knowledge source file knowledge/services/services-list.js
4. The approved application release identifier / Git commit
5. The protected .env file through the organisation's secrets backup process (never in an ordinary source archive)

A backup is restorable only if manifest, source data and Chroma index belong to the same knowledge release.

Recommended approach:

- Stop the application or use a storage-consistent snapshot before copying Chroma files.
- Archive the complete release directory and source file.
- Encrypt backups at rest and in transit.
- Store a checksum with each backup.
- Keep restore points according to organisational retention policy.
- Test restoration on a separate host or directory.

Do not rebuild the vector index as a substitute for restoring a known-good production backup unless a new knowledge release is intentionally being created and evaluated.

## 12. Updating the application and knowledge

### Application code

1. Approve a tagged/reviewed application revision.
2. Back up current configuration and knowledge release.
3. Deploy new code into a separate release directory where possible.
4. Reuse the virtual environment only if dependencies are unchanged; otherwise create a new one and install pinned requirements.
5. Preserve the current Chroma release directory.
6. Run automated tests in staging.
7. Run smoke test and a small end-to-end evaluation.
8. Switch service to the approved release and restart.
9. Monitor logs, latency, errors, disk, memory and CPU.
10. Keep the previous release available for rollback.

### Knowledge update

Knowledge updates are separate from code deployment. Update source data, create a new versioned manifest/index/collection, verify source checksum and vector count, run evaluation, then configure the application to use the new release. Keep the previous release for rollback. Never overwrite a populated Chroma directory.

## 13. Monitoring and troubleshooting

~~~bash
sudo systemctl status gov-assistant
sudo journalctl -u gov-assistant -n 200 --no-pager
sudo journalctl -u gov-assistant -f
sudo systemctl restart gov-assistant
df -h
free -h
ollama list
curl -i http://127.0.0.1:8000/health
curl http://127.0.0.1:11434/api/tags
~~~

| Symptom | Checks |
|---|---|
| Service fails during startup | systemd logs; .env; Python dependencies; manifest; Chroma collection |
| Ollama connection refused | Ollama service, endpoint URL and network access |
| Model not found | ollama list; pull configured BGE-M3 model |
| Embedding dimension error | BGE-M3 model, EMBEDDING_DIMENSIONS=1024, index/manifest compatibility |
| Source checksum mismatch | Source file and manifest from same knowledge release |
| Collection missing or empty | Restore matching Chroma index or build a new release in a new empty path |
| HTTP 429 | Per-IP rate limit; proxy client-IP forwarding and configured limits |
| HTTP 413 | Request body exceeded MAX_REQUEST_BODY_BYTES |
| Browser CORS error | ALLOWED_ORIGINS against exact frontend origin |
| Slow first request | Ollama model loading, CPU/GPU, RAM and initial corpus loading |
| Disk usage increasing | Ollama models, Chroma releases, logs and backups |

## 14. Server acceptance checklist

- [ ] Server OS and resource allocation documented.
- [ ] Python 3.11 environment created and pinned dependencies installed.
- [ ] Ollama installed, enabled and reachable only on private interface.
- [ ] BGE-M3 model present and verified.
- [ ] Matching source, manifest and Chroma index deployed.
- [ ] Application runs under dedicated non-root account.
- [ ] systemd starts service automatically and restarts after failure.
- [ ] HTTPS reverse proxy and certificate configured.
- [ ] Firewall exposes only approved public ports.
- [ ] Production environment values reviewed; secrets protected.
- [ ] CORS origin matches approved portal/widget host.
- [ ] Health endpoint returns HTTP 200.
- [ ] Real chat request returns expected source-grounded answer.
- [ ] Out-of-scope question is handled without fabricated information.
- [ ] Logs, disk, RAM and CPU are observable.
- [ ] Backup completed and restoration procedure tested.
- [ ] Load test completed on target server and results recorded.

## 15. Known limits and release notes

- Current end-to-end evaluation set contains 15 cases. The previously reported 15/15 result is useful as a smoke/evaluation result, not a broad statistical accuracy guarantee.
- The previously reported 60,000-request soak test was performed on the development machine: 100% success, approximately 32.14 requests/second, p95 388.89 ms and p99 461.79 ms. These are not production capacity commitments. Repeat the benchmark on the target server.
- Cache and rate limiting are process-local. Multiple workers/instances do not share state.
- BGE-M3 is used for embeddings; a text-generation LLM is not required.
- The current knowledge manifest has status draft. Do not mark a knowledge release active or treat it as production-approved without explicit validation and approval from the release owner.
- Exact sizing, domain, TLS, firewall, backup retention, monitoring and recovery objectives must be agreed with the server team.

## 16. Handover details to complete before production

| Item | Value |
|---|---|
| Production hostname | To be assigned |
| Server IP / environment | To be shared securely |
| OS version | To be confirmed |
| CPU / RAM / disk / GPU | To be confirmed |
| Deployment path | Example: /opt/gov-assistant |
| Service account | Example: govassistant |
| Public HTTPS origin | To be confirmed |
| Reverse proxy owner | To be confirmed |
| Backup destination and retention | To be confirmed |
| Monitoring / alert contact | To be assigned |
| Approved application tag/commit | To be assigned |
| Approved knowledge release | To be confirmed |

**Ownership:** The server team owns host security, OS updates, reverse proxy, TLS, firewall, service supervision, backups and monitoring. The application owner owns source code, knowledge content, release validation, retrieval evaluation and application-level fixes.
