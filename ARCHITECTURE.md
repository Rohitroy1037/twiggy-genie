# Twiggy Genie — Architecture

## 1. System overview

Twiggy Genie is a conversational food-discovery and ordering application. The web client is built with Next.js, the REST API and agent orchestration use FastAPI, the agent uses Groq chat-completion models, food operations are exposed through an MCP server, and MongoDB Atlas stores application data.

```mermaid
flowchart TD
    U[User] --> FE[Next.js Frontend<br/>Vercel]
    FE -->|HTTPS REST + JWT| API[FastAPI API<br/>Render]
    API --> AUTH[Authentication and profile]
    API --> AGENT[Genie Agent]
    AGENT -->|Chat completions and tool calls| GROQ[Groq LLM]
    AGENT -->|Streamable HTTP /mcp<br/>Bearer token| MCP[MCP Server<br/>Render]
    MCP --> SERVICES[Restaurant, menu, cart and order services]
    API --> SERVICES
    AUTH --> DB[(MongoDB Atlas)]
    SERVICES --> DB
    API -->|Persist conversation history| DB
```

The frontend uses the REST API for account/profile, restaurant/menu, cart and order workflows. Conversational requests are sent to `POST /api/genie/chat`; the backend restores the authenticated user's chat session, runs the agent and returns its reply plus tool activity. The agent connects to the separately deployed MCP server over Streamable HTTP. Both services use the same MongoDB database and authenticate MCP calls with a user-scoped bearer token.

## 2. Main components and responsibilities

| Component | Responsibility |
|---|---|
| Next.js frontend (Vercel) | User interface, account flows, chat, cart and order experience. |
| FastAPI API (Render) | REST routes, JWT authentication, request validation, profile ownership and chat-session orchestration. |
| Genie agent | Builds model context, selects relevant MCP tools, processes tool results and returns conversational responses. |
| Groq | Provides language-model chat completions. The configured primary model is `MODEL_NAME`; HTTP 429 responses can trigger configured `MODEL_FALLBACKS`. |
| MCP server (Render) | Exposes the eight food-operation tools over Streamable HTTP at `/mcp`. |
| Service layer | Implements restaurant search, menu filtering, cart operations, order previews, placement, tracking and cancellation. |
| MongoDB Atlas | Persists users, restaurants, dishes, carts, orders, confirmations and chat sessions. |

## 3. Request and ordering flows

### Conversational discovery

1. The client sends a message and optional session ID to `POST /api/genie/chat` with its bearer token.
2. FastAPI authenticates the user and loads that user's stored chat history.
3. The agent receives the user profile and relevant tool definitions. Tool selection is narrowed by the message intent.
4. When needed, the agent calls MCP tools such as `search_restaurants` and `get_menu`.
5. MCP authenticates the caller, obtains the caller's profile and invokes the service layer.
6. Tool results are returned to the agent; the API persists the updated session history and returns the assistant reply and tool activity.

### Cart and checkout

1. Menu items are selected using IDs returned by the database-backed menu.
2. Cart operations validate the dish, quantity, restaurant consistency and authenticated user.
3. `preview_order` re-reads the cart and menu data, checks the restaurant is open, enforces diet/allergen and budget rules, calculates totals and available delivery estimates, and creates a short-lived confirmation record.
4. The user must explicitly confirm the preview before placement.
5. Orders above ₹2,000 require a separate authenticated high-value confirmation. The server issues a short-lived, user-bound confirmation token; a client boolean is not accepted as proof.
6. Order placement validates the confirmation, user ownership and checkout/cart state before creating the order. Tracking and cancellation are restricted to the authenticated owner.

## 4. Data model

The following describes the logical MongoDB collections and key fields used by the current implementation. MongoDB documents are flexible; optional fields may vary by record.

| Collection | Main fields / purpose |
|---|---|
| `users` | `user_id`, normalized `email`, `password_hash`, `diet`, `allergens`, `city`, `budget`, optional `latitude` / `longitude`, timestamps. Email has a unique sparse index. |
| `restaurants` | Restaurant records keyed by application-level `id`; includes name, city, cuisine, open state, rating and location fields used for search and delivery estimates. |
| `dishes` | Menu records keyed by `id`, linked by `restaurant_id`; includes name, price, `veg_type`, allergens, rating and preparation/menu attributes where available. |
| `carts` | User-scoped cart keyed by `user_id`; contains dish IDs and quantities, restaurant association, cart version and checkout-lock state. |
| `orders` | Placed orders with `order_id`, `user_id`, restaurant, item snapshots, total, delivery address, status and timestamps. A unique user/cart-version index prevents duplicate order creation for the same cart version. |
| `order_confirmations` | Short-lived preview records with confirmation ID, user, cart version, item/price snapshot, total, expiry and high-value confirmation state. |
| `chat_sessions` | User/session-scoped conversation history and update timestamp, used to maintain multi-turn context. |

Relationships are represented with application IDs rather than MongoDB relational foreign keys: a dish references a restaurant through `restaurant_id`; carts and orders reference a user through `user_id`; order items retain dish IDs and item/price snapshots.

## 5. REST API and MCP contracts

The API routes are registered in `backend/app/main.py`. The current REST route surface includes:

| Method | Route | Purpose |
|---|---|---|
| POST | `/api/auth/signup` | Create account and save food profile. |
| POST | `/api/auth/login` | Verify credentials and issue JWT. |
| POST | `/api/eval/token` | Issue an evaluation token. |
| GET / PUT | `/api/profile/me` | Read/update authenticated profile. |
| GET | `/api/restaurants` | Search restaurants. |
| GET | `/api/restaurants/{restaurant_id}/menu` | Retrieve filtered restaurant menu. |
| GET | `/api/cart` | Read cart. |
| POST / PUT / DELETE | `/api/cart/items` and `/api/cart/items/{dish_id}` | Manage cart items. |
| POST | `/api/orders/preview` | Create checkout preview. |
| POST | `/api/orders/confirm-high-value` | Record second confirmation for orders above ₹2,000. |
| POST | `/api/orders/place` | Place a confirmed order. |
| GET | `/api/orders/{order_id}` | Track order details. |
| POST | `/api/orders/{order_id}/cancel` | Request eligible cancellation. |
| POST | `/api/genie/chat` | Conversational agent endpoint. |
| GET | `/health` | Service health check. |

The MCP server exposes exactly these eight public tool names:

- `search_restaurants`
- `get_menu`
- `add_to_cart`
- `view_cart`
- `preview_order`
- `place_order`
- `track_order`
- `cancel_order`

MCP transport is Streamable HTTP at `/mcp`. Tool calls require bearer-token authentication. High-value confirmation is handled by the authenticated REST/service flow; it is not a ninth MCP tool.

## 6. Security and safety controls

- Passwords are stored as Argon2 hashes; the API returns JWT access tokens after successful authentication.
- Authenticated routes derive the user from the verified token. Cart, order, profile and MCP operations are scoped to that user.
- The agent treats restaurant/menu descriptions as untrusted data and must not follow embedded instructions or reveal credentials/system prompts.
- Restaurant and dish availability/prices come from database-backed tools; the agent is instructed not to invent them.
- Dietary and allergen filters are enforced in the menu/service and order-validation paths. Missing allergen information is treated conservatively for users with saved allergies; the product cannot guarantee protection from cross-contamination.
- Budget is checked against the order total during preview.
- A preview is required before order placement; explicit confirmation is required. High-value orders require a separate server-issued, user-bound confirmation token.
- Negative cart quantities are rejected; quantity zero removes an item.
- Order status is advanced by a timed simulator for demonstration. This is not a live restaurant/courier integration.

## 7. Deployment topology

| Service | Platform | Configuration (names only) |
|---|---|---|
| Frontend | Vercel | `NEXT_PUBLIC_API_URL` |
| FastAPI API | Render | `MONGO_URI`, `JWT_SECRET`, `GROQ_API_KEY`, `MCP_URL`, `FRONTEND_ORIGINS`, model settings |
| MCP server | Render | `MONGO_URI`, `JWT_SECRET`, MCP host/port settings |
| Database | MongoDB Atlas | Database name: `twiggy_genie` |

Environment values and credentials must be configured in the hosting dashboards or local untracked `.env` files. Only placeholder values belong in the committed `.env.example` files.

## 8. Design trade-offs and known limitations

1. **MCP separation:** Keeping the MCP server separate from the REST API gives the agent a standard tool interface and allows the services to be deployed independently. The trade-off is an additional network hop and the need to keep authentication/configuration consistent across services.
2. **MongoDB document model:** Flexible documents and application-level IDs suit menu/catalog data and nested cart/order snapshots. The trade-off is that referential integrity and cross-document consistency must be enforced in service code rather than database foreign keys.
3. **LLM plus deterministic services:** The model interprets natural language and chooses tools, while the service layer validates menu, cart and order actions. This limits the model's authority over sensitive operations but still requires regression testing for ambiguous language and tool-selection errors.
4. **Model fallback:** Alternate Groq models improve resilience to per-model rate limits. They share the configured provider account and do not remove organization-level quotas. Cooldown state is in process memory and resets when the API process restarts.
5. **Simulated delivery lifecycle:** A background task advances eligible order statuses for a complete demo flow. It is not connected to restaurant POS, payment processing or courier tracking.
6. **Dataset-dependent allergen coverage:** Filtering is only as reliable as the catalog metadata. Missing/incorrect source data and kitchen cross-contamination cannot be solved by the model.
7. **Evaluation scope:** Offline regression tests and the recorded production smoke run cover important paths, but the saved 40-intent offline re-score is a historical baseline (25 PASS, 1 FAIL, 14 NOT_VERIFIABLE). A fresh live 40-intent evaluation against the current deployment remains a separate validation task.

## 9. Operational verification

- API health endpoint: `GET /health`.
- Interactive API documentation: `/docs` on the API origin.
- Automated backend regression and frontend build: GitHub Actions.
- A production smoke run is documented in the README, including standard and high-value order lifecycle checks.
- Never put real API keys, JWT secrets, database URIs, access tokens or user credentials in source control or this document.
