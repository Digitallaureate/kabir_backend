# Kabir — API Registry

Version: 0.1 (draft) | Inventory date: 2026-12-16

Source: updated supplied OpenAPI 3.1.0 snapshot, Kabir Backend 1.0.0; earlier chat incident reports. The environment and deployed revision of the snapshot are not verified. This registry describes this backend only, not all Cloud Run services or Firebase Functions.

## Snapshot comparison

- 15 documented operations (8 GET, 7 POST), 48 schemas; 16 tracked APIs including the missing historical completions route.
- Added `/api/chat/send-image-message`; no existing path definitions or existing schemas changed relative to the previous supplied snapshot.
- Added schemas: `ImageChatMessageRequest`, `ImageChatMessageResponse`, `EnumChatMessageType`, `GenericResponse_ImageChatMessageResponse_`.
- Security declarations: 6 HTTPBearer, 3 APIKeyHeader, 6 not declared.
- The image route is not marked deprecated in this snapshot. Its continued support is required based on the owner report; runtime and deployment are unverified.

## Endpoint inventory

Consumer hints below are hypotheses, not verified call sites. No dev or production deployment has been verified. A missing OpenAPI route is not proof that it is unavailable at runtime or unused.

| ID | Method | Endpoint | Purpose | Success | Auth documented | Consumer hint | Snapshot | Dev | Prod | Consumer verification |
|---|---|---|---|---|---|---|---|---|---|---|
| SYS-002 | GET | `/api/health` | Health Check | 200 | Not declared | Monitoring / operations | Present | Unknown | Unknown | Unverified |
| SYS-003 | GET | `/api/collections` | Get Collections | 200 | Not declared | Developer / internal tooling | Present | Unknown | Unknown | Unverified |
| SITE-001 | GET | `/historical-site/nearby` | Get Nearby Historical Sites | 200 | HTTPBearer | Flutter discovery | Present | Unknown | Unknown | Unverified |
| AI-001 | POST | `/process-text/` | Process Text | 200 | Not declared | Flutter chat / media search | Present | Unknown | Unknown | Unverified |
| FCM-001 | POST | `/api/fcm/save-fcm-token` | Save Fcm Token | 200 | HTTPBearer | Flutter notification registration | Present | Unknown | Unknown | Unverified |
| SVC-001 | GET | `/api/services` | List Services | 200 | Not declared | Service listing UI | Present | Unknown | Unknown | Unverified |
| SVC-002 | GET | `/api/services/{service_id}/form` | Get Service Form | 200 | Not declared | Service form UI | Present | Unknown | Unknown | Unverified |
| CHAT-001 | POST | `/api/chat/get-or-create` | Get Or Create Chat | 200 | HTTPBearer | Flutter chat creation | Present | Unknown | Unknown | Unverified |
| CHAT-002 | POST | `/api/chat/send-message` | Send Chat Message | 201 | HTTPBearer | New Flutter chat | Present | Unknown | Unknown | Unverified |
| HOME-001 | POST | `/api/home/feed` | Get Home Feed | 200 | HTTPBearer | Flutter home | Present | Unknown | Unknown | Unverified |
| BLOG-001 | GET | `/api/blog/requests` | Get Blog Requests | 200 | APIKeyHeader | Blog admin panel | Present | Unknown | Unknown | Unverified |
| BLOG-002 | GET | `/api/blog/requests/{request_id}` | Get Blog Request Detail | 200 | APIKeyHeader | Blog admin panel | Present | Unknown | Unknown | Unverified |
| BLOG-003 | POST | `/api/blog/requests/{request_id}/blog` | Create Blog | 201 | APIKeyHeader | Blog admin panel | Present | Unknown | Unknown | Unverified |
| SYS-001 | GET | `/` | Root | 200 | Not declared | Operations / browser | Present | Unknown | Unknown | Unverified |
| CHAT-003 | POST | `/api/chat/send-image-message` | Legacy image analysis | 200 | HTTPBearer | Released Flutter app | Present | Unknown | Unknown | Production dependency reported by owner |
| CHAT-004 | POST | `/api/chat/completions` | Legacy OpenAI proxy | 200 (prior contract) | Verify | Earlier Flutter client | Missing; removal reported | Unknown | Unknown | Unverified |

## Contract references from the supplied snapshot

| ID | Request body / parameters | Success response schema | Operation ID |
|---|---|---|---|
| SYS-002 | None declared | 200: Unspecified | `health_check_api_health_get` |
| SYS-003 | None declared | 200: Unspecified | `get_collections_api_collections_get` |
| SITE-001 | latitude (query, required); longitude (query, required); radius (query, optional); limit (query, optional); category (query, optional) | 200: GenericResponse_HistoricalSitesResponse_ | `get_nearby_historical_sites_historical_site_nearby_get` |
| AI-001 | ProcessTextRequest | 200: GenericResponse_ProcessTextResponse_ | `process_text_process_text__post` |
| FCM-001 | FCMTokenRegisterRequest | 200: GenericResponse_FCMTokenRegisterResponse_ | `save_fcm_token_api_fcm_save_fcm_token_post` |
| SVC-001 | page (query, optional); limit (query, optional) | 200: Unspecified | `list_services_api_services_get` |
| SVC-002 | service_id (path, required) | 200: Unspecified | `get_service_form_api_services__service_id__form_get` |
| CHAT-001 | GetOrCreateChatRequest | 200: GenericResponse_GetOrCreateChatResponse_ | `get_or_create_chat_api_chat_get_or_create_post` |
| CHAT-002 | ChatMessageRequest | 201: GenericResponse_ChatMessageResponse_ | `send_chat_message_api_chat_send_message_post` |
| HOME-001 | HomeFeedRequest | 200: GenericResponse_HomeFeedResponse_ | `get_home_feed_api_home_feed_post` |
| BLOG-001 | status (query, optional); page (query, optional); limit (query, optional) | 200: GenericResponse_BlogResponse_ | `get_blog_requests_api_blog_requests_get` |
| BLOG-002 | request_id (path, required); message_limit (query, optional) | 200: GenericResponse_BlogRequestDetail_ | `get_blog_request_detail_api_blog_requests__request_id__get` |
| BLOG-003 | CreateBlogRequest; request_id (path, required) | 201: GenericResponse_CreateBlogResponse_ | `create_blog_api_blog_requests__request_id__blog_post` |
| SYS-001 | None declared | 200: Unspecified | `root__get` |
| CHAT-003 | ImageChatMessageRequest | 200: GenericResponse_ImageChatMessageResponse_ | `send_chat_image_message_api_chat_send_image_message_post` |

## Consumer mapping (one row per client / version)

| API ID | Client / repo | Feature / screen | Exact file and function | Release / build | Environment | Last observed call (UTC) | Evidence |
|---|---|---|---|---|---|---|---|
| CHAT-003 | Flutter | Image upload / analysis | TBD | TBD | Production dependency reported | TBD | Owner report; verify released source and logs |
| CHAT-002 | Flutter (candidate) | Chat messaging | TBD | TBD | TBD | TBD | Source contract only |
| CHAT-004 | TBD | OpenAI proxy | TBD | TBD | TBD | TBD | Prior implementation; audit required |

## Status definitions

- Snapshot: present / missing / hidden (verified separately).
- Deployment per environment: unknown / deployed / not deployed; include URL, revision, commit and verification date.
- Consumer: unverified / confirmed / no supported consumers found (with evidence).
- Lifecycle: active / deprecated / retired; do not infer from deployment or usage alone.
- Unknown is not unused. Zero traffic alone is not sufficient evidence to remove a mobile API.

## Priority checks

1. CHAT-003 is now documented in the updated snapshot. Test runtime HTTP 200, original payload and response, actual image analysis and Firestore compatibility. `image_url` is optional/nullable in the schema; verify missing-image handling against the previous release.
2. Obtain production OpenAPI, deployment revision and release commit. Compare method + full path and request/response schemas.
3. Audit Flutter source at actual released tags, current development branch, website, admin/customer panels, Cloud Functions and other Cloud Run services. Record exact call sites and versions.
4. Review production request logs for endpoint usage (including 404s); normalize dynamic IDs and consider log retention / coverage.
5. Verify CHAT-004 usage before retiring it; if restoring the proxy, require authentication, authorization and controlled payloads.
6. Review security: no OpenAPI security declaration on `/api/collections` or `/process-text/`; nearby sites declares HTTPBearer but its description says Firebase verification is skipped. Verify actual enforcement, not only schema.
7. Keep dev/prod data and credentials isolated; preserve existing production base URL.

## Change policy

Every API change must include impact analysis, registry updates, contract and regression tests against supported released clients, and a rollback plan. Breaking changes require a new contract or a compatibility adapter. Retire only after verifying supported consumers and explicitly approving the removal.

## Outstanding evidence

Production and dev URLs/revisions, source paths, app versions, traffic observations, exact runtime authentication, hidden routes, service dependencies and lifecycle decisions remain unverified.
