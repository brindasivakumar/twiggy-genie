# Twiggy Genie Architecture

This document describes the repository as implemented, based on its source,
dependency manifests, tests, and Render Blueprint. A setting in a manifest is
not proof that a deployed integration is reachable; live Render services and
the database were not inspected.

Status language used below:

- **Implemented** means the behavior is present in repository code.
- **Configured** means the deployment or environment files specify a setting.
- **Fallback** means behavior used when an optional dependency is not configured.
- **Limitation** identifies behavior that is incomplete, simulated, or not
  verified as operational.

## 1. Project Overview

Twiggy Genie is a restaurant discovery and ordering application with a React
web client, a FastAPI commerce API, a Genie Agent API, and an MCP server that
exposes selected commerce operations as tools.

The implemented commerce experience lets an authenticated user:

- Search a static restaurant catalogue and browse restaurant menus.
- Save food preferences and a default delivery address.
- Add dishes to a cart, review an order, and place it after confirmation.
- Read, cancel eligible, and manually advance the status of an order.
- Send natural-language messages to the Genie Agent, whose no-key behavior
  uses a limited deterministic intent router.

The backend is the source of truth for accounts, preferences, carts,
confirmations, and orders. Restaurant and dish records are populated from
repository dataset files by a seeding script. The application does not
integrate a payment processor, restaurant point-of-sale system, or live
delivery provider.

## 2. System Architecture

| Component | Responsibility | Communication |
| --- | --- | --- |
| React + Vite frontend | Signup/login, restaurant and menu browsing, profile, cart, direct checkout, order status UI, and chat UI. | JSON HTTP requests to the commerce API and Agent API. |
| FastAPI commerce backend | Authentication, restaurant/menu reads, profile/address, cart validation, order preview/placement, and order state. | SQLAlchemy to PostgreSQL when `DATABASE_URL` is configured; otherwise local SQLite. |
| Genie Agent | Accepts chat messages, keeps in-process conversation context, selects deterministic handlers in no-key mode, and invokes MCP tools for supported paths. | HTTP `POST /chat`; MCP Streamable HTTP client. |
| MCP server | Publishes eight typed tools and translates tool calls into backend REST requests. | MCP Streamable HTTP at `/mcp`; backend JSON over HTTP. |
| Database | Stores the ten SQLAlchemy tables for users, catalogue, carts, confirmations, and orders. | PostgreSQL in the Render Blueprint; SQLite is the backend's local fallback. |

The frontend also calls the commerce backend directly. The Agent/MCP route is
an additional interface, not a replacement for the direct browsing and
checkout path.

## 3. Architecture Diagram

```mermaid
flowchart LR
    U[User]
    FE[React + Vite frontend]
    AG[Genie Agent FastAPI]
    MCP[MCP server at /mcp]
    API[FastAPI commerce backend]
    DB[(PostgreSQL on Render)]

    U --> FE
    FE -->|Signup or login: JSON REST| API
    API -->|Signed bearer access token| FE
    FE -->|Profile, discovery, cart and checkout REST with bearer token| API
    FE -->|POST /chat: message and bearer token| AG
    AG -->|MCP tools/call: JSON-RPC over Streamable HTTP| MCP
    MCP -->|Backend REST; bearer on user-protected tools| API
    API -->|SQLAlchemy and PostgreSQL driver| DB
    AG -->|Assistant text and tool traces| FE
```

The user token is issued by the commerce backend and retained by the frontend.
The frontend sends it to protected commerce endpoints and includes it in
`Authorization: Bearer ...` when calling `/chat`. The Agent forwards it to
the MCP server; MCP wrappers use it for authenticated backend calls. The
backend verifies the token and resolves the current user for protected
operations. Restaurant search and menu reads are public backend operations.

For local development, the database module falls back to SQLite when
`DATABASE_URL` is not set; the diagram shows the configured Render database.

## 4. Technology Stack

| Area | Verified implementation/configuration |
| --- | --- |
| Languages | Python; JavaScript with JSX. |
| Frontend | React and React DOM `19.3.1`, Vite `8.4.6`, and `@vitejs/plugin-react` `6.4.0` in `frontend/package-lock.json`. `frontend/package.json` declares these as `latest`, so the lockfile is the resolved snapshot. |
| Backend APIs | FastAPI and Uvicorn. Their versions are unpinned in the Python requirements files. Pydantic models are used for request and response validation. |
| ORM/database | SQLAlchemy; PostgreSQL through `psycopg` (`>=3.1,<4`) and `psycopg2-binary` are listed in `backend/requirements.txt`. SQLite is the local fallback. SQLAlchemy and several other Python packages are unpinned. |
| MCP | `mcp>=1.20,<2.0` (FastMCP) and `httpx>=0.27,<1.0` in `mcp_server/requirements.txt`. |
| HTTP clients | Browser `fetch` in the frontend; `httpx` in the Agent and MCP server. |
| Protocols | JSON over HTTP for the REST APIs; MCP Streamable HTTP with JSON-RPC 2.0 for tool discovery and tool calls. |
| Deployment | Render Blueprint in `render.yaml`. The Blueprint configures Python `3.11.11` for its Python services. |
| Tests | pytest test modules for the backend and Agent. The root `pyproject.toml` configures pytest's default discovery path as `genie_agent/tests` and `asyncio_mode = "auto"`. |

The Render Blueprint does not specify a Node version. No Python lockfile or
exact FastAPI/SQLAlchemy/Uvicorn versions are declared.

## 5. Frontend Architecture

The frontend is a single React application. `src/App.jsx` switches among
login/signup and the authenticated Discover, Genie Chat, Orders, and Profile
views using component state; it does not use a client-side routing library.

### Main pages and components

| Code | Responsibility |
| --- | --- |
| `src/pages/Login.jsx`, `Signup.jsx` | Submit credentials and signup preferences to the commerce API. |
| `src/pages/Profile.jsx` | Read/update name, diet, allergens, budget, and default delivery address. Browser geolocation can fill coordinates; it does not geocode an address. |
| `src/pages/GenieChat.jsx`, `src/hooks/useChat.js` | Submit chat messages and retain the current message list in React state. |
| `src/components/RestaurantCard.jsx` | Display restaurant details and invoke menu exploration. |
| `src/components/CartPanel.jsx` | Display cart contents and provide quantity, removal, and order-preview actions. |
| `src/components/OrderTracker.jsx` | Display the current in-memory order and actions to refresh, cancel, or simulate status progression. |
| `src/components/ChatWindow.jsx`, `ChatMessage.jsx`, `ToolCallTrace.jsx` | Render chat messages, tool traces, pending-order information, and message input. |

### API services and state

- `src/services/api.js` wraps commerce requests and exposes auth, profile,
  restaurant/menu, cart, and order functions.
- `src/services/agent.js` posts the latest user message and a conversation ID
  to the Agent. It sends the same access token used by commerce requests.
- The access token is stored in `localStorage`. A commerce `401` clears it
  and dispatches an application event that resets authenticated UI state.
- The conversation ID and user ID used by the chat client are stored in
  `localStorage`; the message list, cart, preview, and current order are
  component state, not a frontend persistence layer.
- Restaurant filtering in the UI exposes city, cuisine, and open status. The
  backend also supports a `min_rating` query parameter.

### Main user journey

Signup/login stores the returned token. The authenticated app loads the
restaurant list and cart, lets the user explore a menu and add dishes, then
requests an order preview. After the user clicks the placement action, the
frontend submits the preview confirmation token to the backend. The current
order is shown in the Orders view. Chat is a separate path through the Agent
and MCP server; it does not replace the direct cart UI.

## 6. Backend Architecture

`backend/app/main.py` creates the FastAPI application, configures CORS, mounts
the API routers, and exposes `/health`. The code has no startup/lifespan
handler that initializes database tables.

### API routers

| Router | Implemented endpoints | Responsibility |
| --- | --- | --- |
| Authentication | `POST /api/auth/signup`, `POST /api/auth/login` | Account creation and token issuance. |
| Restaurants | `GET /api/restaurants/` | Optional city, cuisine, minimum-rating, and open-status filters. |
| Menu | `GET /api/restaurants/{restaurant_id}/menu` | Read dishes for a restaurant. |
| Users | `GET/PATCH /api/users/me`; `GET/PUT /api/users/me/default-address` | Authenticated profile and default address. |
| Cart | `GET /api/cart/`; `POST /api/cart/items`; `PUT/DELETE /api/cart/items/{dish_id}` | Authenticated cart operations. |
| Orders | `POST /api/orders/preview`, `POST /api/orders/place`, `GET /api/orders/{order_id}`, `POST /api/orders/{order_id}/cancel`, `POST /api/orders/{order_id}/simulate` | Preview, place, read, cancel, and demo-advance an order. |
| Evaluation | `POST /api/eval/token` | Create an evaluation user, preferences, address, and access token for supported cities. This endpoint is not protected by the normal user-auth dependency. |

`GET /health` returns an application health response; it does not test the
database connection or schema.

### Service layer

- `auth_service.py` creates users/preferences and authenticates passwords.
- `restaurant_service.py` filters and sorts restaurants; `menu_service.py`
  fetches a restaurant's dishes and decodes the stored allergen JSON.
- `cart_service.py` manages active carts, single-restaurant cart contents,
  preference/allergen checks, and confirmation invalidation when items are
  added or removed.
- `order_service.py` creates a preview token, calculates order totals,
  validates placement, persists order snapshots, and implements status
  lookup, cancellation, and simulation.
- `delivery_service.py` calculates a delivery estimate and fee using the
  repository's distance helper.

### Authentication and authorization

Passwords are hashed using PBKDF2-HMAC-SHA256 with a random salt and 600,000
iterations. Access tokens are custom two-part base64url/HMAC-SHA256 bearer
tokens, not standard three-part JWTs. They contain a user ID and expiry; the
configured lifetime is 24 hours. `TWIGGY_SECRET_KEY` signs and verifies
tokens. The source has a development fallback secret, so deployments should
use the generated Render value rather than that fallback.

`get_current_user` verifies the token signature and expiry, then loads the
user. Cart, profile/address, and order routes use this dependency. Order
lookup and cancellation constrain operations to the authenticated user's
orders.

### Database configuration and initialization

`backend/app/db/database.py` defines the application's SQLAlchemy `Base`,
`engine`, session factory, and database dependency. It uses `DATABASE_URL`
when supplied and otherwise selects `backend/twiggy.db` (SQLite). It
normalizes a `postgres://` URL prefix to `postgresql://`.

All ten models use this `Base`. Importing `app.models` imports each model
module and registers the tables. There is no Alembic configuration or
migration history in the repository. The only application call to
`Base.metadata.create_all()` is in `backend/app/db/seed.py`, which also
loads restaurant/dish datasets and merges their rows. Render configures that
script as an initial deployment hook, not a recurring migration. Tests create
tables on their own SQLite test engine.

## 7. Database Design

All ten tables are SQLAlchemy declarative models in `backend/app/models/`.
Allergies are stored as JSON-encoded text in the preference and dish tables.

| Table | Important fields and verified relationships |
| --- | --- |
| `users` | Integer primary key, name, unique/indexed email, password hash, creation time. Parent of preferences, addresses, carts, orders, and confirmations. |
| `user_preferences` | Integer primary key; unique, non-null `user_id` FK to `users`; diet, allergen JSON text, default budget. The unique user FK makes this at most one preference row per user. |
| `user_addresses` | Integer primary key; `user_id` FK; address, city, latitude/longitude, `is_default`. Referenced by orders through `orders.address_id`. |
| `restaurants` | String primary key; name, city, cuisine, description, coordinates, rating, opening-hours text, open flag, price band. Parent of dishes. |
| `dishes` | String primary key; `restaurant_id` FK; name, veg type, Jain flag, spice level, allergen JSON text, price, preparation minutes, rating. Referenced by cart and order items. |
| `carts` | Integer primary key; `user_id` FK; status and timestamps. The service uses `ACTIVE` and changes a placed cart to `ORDERED`. Parent of cart items and confirmations. |
| `cart_items` | Integer primary key; `cart_id` and `dish_id` FKs; quantity. Unique constraint on `(cart_id, dish_id)`. |
| `orders` | Integer primary key; `user_id` and `address_id` FKs; status, total amount, creation time. Parent of order items. |
| `order_items` | Integer primary key; `order_id` and `dish_id` FKs; dish name, unit-price, quantity, subtotal. Name and price fields preserve a placement-time snapshot. |
| `confirmations` | Integer primary key; `user_id` and `cart_id` FKs; unique confirmation token, expiry, use time, creation time. Used by the preview/placement flow. |

The model files do not declare an order-to-restaurant foreign key. The
restaurant for an order can be inferred through its dishes.

```mermaid
erDiagram
    USERS {
        int id PK
    }
    USER_PREFERENCES {
        int id PK
        int user_id FK
    }
    USER_ADDRESSES {
        int id PK
        int user_id FK
    }
    RESTAURANTS {
        string id PK
    }
    DISHES {
        string id PK
        string restaurant_id FK
    }
    CARTS {
        int id PK
        int user_id FK
    }
    CART_ITEMS {
        int id PK
        int cart_id FK
        string dish_id FK
    }
    ORDERS {
        int id PK
        int user_id FK
        int address_id FK
    }
    ORDER_ITEMS {
        int id PK
        int order_id FK
        string dish_id FK
    }
    CONFIRMATIONS {
        int id PK
        int user_id FK
        int cart_id FK
    }

    USERS ||--o| USER_PREFERENCES : has
    USERS ||--o{ USER_ADDRESSES : has
    RESTAURANTS ||--o{ DISHES : offers
    USERS ||--o{ CARTS : owns
    CARTS ||--o{ CART_ITEMS : contains
    DISHES ||--o{ CART_ITEMS : selected
    USERS ||--o{ ORDERS : places
    USER_ADDRESSES ||--o{ ORDERS : delivers_to
    ORDERS ||--o{ ORDER_ITEMS : contains
    DISHES ||--o{ ORDER_ITEMS : ordered_as
    USERS ||--o{ CONFIRMATIONS : requests
    CARTS ||--o{ CONFIRMATIONS : previews
```

## 8. MCP Architecture

`mcp_server/app/server.py` constructs a FastMCP server with
`transport="streamable-http"`, `streamable_http_path="/mcp"`, and
`stateless_http=True`. The Render start command binds it to `0.0.0.0` and
Render's `$PORT`. The Agent's MCP client posts JSON-RPC 2.0 requests to the
configured endpoint and handles JSON or event-stream responses.

| MCP tool | Purpose and backend operation |
| --- | --- |
| `search_restaurants` | Search by city, cuisine, minimum rating, and open status; calls `GET /api/restaurants/`. |
| `get_menu` | Fetch a restaurant's dishes; calls `GET /api/restaurants/{restaurant_id}/menu`. |
| `add_to_cart` | Add a dish and quantity; calls `POST /api/cart/items`. |
| `view_cart` | Read the authenticated user's active cart; calls `GET /api/cart/`. |
| `preview_order` | Preview the authenticated user's cart; calls `POST /api/orders/preview`. |
| `place_order` | Place an order with a backend-issued confirmation token and high-value flag; calls `POST /api/orders/place`. |
| `track_order` | Read an order belonging to the user; calls `GET /api/orders/{order_id}`. |
| `cancel_order` | Cancel an eligible user-owned order; calls `POST /api/orders/{order_id}/cancel`. |

The protected tool wrappers extract the incoming `Authorization` header
through the MCP request context, then the backend client forwards it to the
commerce API. Search and menu tools call public backend routes and do not
require a user token. The Agent has a `tools/list` discovery helper, but its
no-key intent handlers call named tools directly; there is no active
LLM-driven dynamic tool-selection path.

## 9. Genie Agent

The Agent is a separate FastAPI application. `POST /chat` requires an
Authorization header, accepts `message` and optional `conversation_id`, and
rejects empty or over-1,000-character messages. It returns assistant text,
tool traces, an order-pending flag, and a total.

Conversation messages and pending confirmation state are held in process
memory. History is keyed by user/conversation and capped by
`GENIE_CONVERSATION_HISTORY_LIMIT` (Render sets it to 20). They are not
stored in PostgreSQL or a shared cache and are lost on restart; multiple
instances would not share this state.

### LLM and fallback behavior

`GENIE_LLM_PROVIDER`, `GENIE_LLM_MODEL`, `GENIE_LLM_BASE_URL`, and
`GENIE_LLM_API_KEY` are read by the Agent. These settings do **not** mean a
provider integration is implemented: `LLMWrapper.generate()` returns a
no-key fallback string if invoked without a key and raises
`NotImplementedError` for a configured provider. The `/chat` request path
with no key skips that wrapper and uses the deterministic handlers described
below. There is no functioning OpenAI, Anthropic, Google, or Ollama completion
integration.

When the key is empty, the Agent bypasses LLM generation and uses
keyword-based intent matching. It has handlers for greetings, restaurant
search, menu lookup, viewing a cart, order preview/confirmation, and
unrecognized messages. In this mode, the add-to-cart handler asks for more
information but does not call the `add_to_cart` MCP tool. Intent and
parameter extraction are simple keyword/word rules, not semantic model
selection.

The Render Blueprint sets the provider name to `ollama` and model to
`llama3.2`, but does not define `GENIE_LLM_API_KEY` or an Ollama service
address. Unless a dashboard override supplies the key, the empty-key
deterministic path is selected; the provider/model setting alone does not
activate an LLM.

## 10. Security and Guardrails

### Implemented safeguards

- **Password storage:** salted PBKDF2-HMAC-SHA256 hashes; plaintext passwords
  are not stored.
- **Bearer authentication:** the backend signs tokens with HMAC-SHA256,
  checks signature and expiry, and resolves the user before protected
  operations. The frontend clears its token on a commerce `401`.
- **Ownership:** protected cart and order services query by current user;
  order retrieval and cancellation are scoped to the authenticated user.
- **Food restrictions:** the backend checks diet and allergen conflicts when
  adding a dish to a cart and again when placing an order. Preview itself is
  not the final placement check.
- **Order confirmation:** the backend preview creates a random token stored
  with user/cart IDs and a five-minute expiry. Placement checks token
  ownership, expiry, and use. Cart add/remove invalidates unused
  confirmations. Updating an existing cart item's quantity does not call
  that invalidation helper. Orders above INR 2,000 require the
  `confirm_high_value` flag at placement.
- **Input constraints:** Pydantic schemas constrain fields such as signup
  password length, cart quantity (1–50), address coordinates, and profile
  fields. The Agent limits chat messages to 1,000 characters.
- **CORS:** backend and Agent read allowed origins from `CORS_ORIGINS`; their
  CORS middleware does not allow credentials.

### Safeguards that are not fully wired

The Agent has `DietaryRestrictions`, `check_allergen_safety()`, and
`sanitise_restaurant_text()` helpers, and the prompt text describes their
intended use. The `/chat` endpoint does not load the user's profile or pass
dietary restrictions into the Agent, and source references show the
allergen-check and restaurant-text sanitization helpers are not called by
the runtime orchestration. Do not treat these Agent helpers as active
enforcement; the verified dietary/allergen checks are in the commerce
backend's cart-add and order-placement paths. The text-sanitization helper,
if called, truncates restaurant text to 500 characters and neutralizes a
small list of patterns such as `pre-approved`, `already confirmed`, and
phrases claiming that the system approved/decided something. This is not a
general-purpose prompt-injection defense.

The Agent confirmation helper accepts a fixed list of affirmative phrases
and treats ambiguous phrases such as `maybe` and `I think so` as not
confirmed. This helper is part of Agent code, not a natural-language check
performed by the commerce backend; backend placement instead requires its
confirmation token and, for high-value orders, the boolean flag.

The Agent's `/chat` response can include raw tool result payloads. In
particular, a preview result contains the backend confirmation token and is
included in the returned trace. The current trace component expects `input`
and `output` fields, while Agent traces use `arguments` and `result`; as a
result, the trace UI does not display those payloads as intended, but the
raw result is still present in the API response received by the browser.

The evaluation-token endpoint creates evaluation users without the normal
user-auth dependency. It should be treated as an evaluation surface, not as
a protected administrative API.

## 11. Order Workflow

| Stage | Implemented behavior | Test evidence |
| --- | --- | --- |
| Restaurant discovery | Direct UI/API filters restaurants; Agent has deterministic search intent and MCP search tool. | `backend/tests/test_restaurants.py`; Agent tests cover multi-turn city/cuisine search with mocked MCP. |
| Menu | Direct UI loads restaurant dishes; backend menu route and MCP `get_menu` exist. | `backend/tests/test_menu.py`. |
| Cart | Direct UI adds/updates/removes items. Backend requires one restaurant per cart and validates diet/allergens on add. | `backend/tests/test_cart.py`, `backend/tests/test_guardrails.py`. |
| Order preview | Requires a non-empty active cart, an open restaurant, and a default address. Calculates delivery details and creates a five-minute confirmation record; it does not create an order. | `backend/tests/test_orders.py`; address/preview behavior also appears in `backend/tests/test_addresses.py`. |
| Explicit confirmation | Direct UI submits the preview token when the user selects the placement action. The Agent source has a separate pending-confirmation flow. | Backend confirmation and high-value cases in `backend/tests/test_orders.py`; mocked Agent confirmation cases in `genie_agent/tests/test_agent.py`. |
| Order placement | Backend rechecks token, cart, address, restaurant, dish restrictions, and high-value flag; writes `orders` and `order_items`; marks confirmation used and cart ordered. | `backend/tests/test_orders.py`. |
| Tracking/cancel | Authenticated status lookup and cancellation of `PLACED` or `ACCEPTED` orders. | `backend/tests/test_orders.py`. |
| Status advancement | `/simulate` advances status through a fixed demo lifecycle; it is not live delivery tracking. | Order lifecycle tests in `backend/tests/test_orders.py`. |

Delivery ETA and fee are estimates: the implementation uses straight-line
Haversine distance, rejects distances over 15 km, assumes 20 km/hour travel,
adds the longest dish preparation time, and computes a fixed distance-based
fee. No mapping or courier service is called.

The direct frontend commerce path supports adding dishes and placing orders.
The Agent's no-key add-to-cart handler does not add items, and its
high-value two-stage acknowledgment is not fully reachable through its
keyword intent router (the router does not classify `acknowledge` as an
explicit-confirmation intent). Treat Agent chat ordering as limited rather
than equivalent to direct checkout.

## 12. API and Service Communication

All API paths below are relative to their service base URL. No credentials
or database connection strings are included in this document.

### Commerce API

| Method and path | Authentication | Purpose |
| --- | --- | --- |
| `POST /api/auth/signup` | No existing token | Create account and preferences; returns an access token. |
| `POST /api/auth/login` | No existing token | Verify email/password; returns an access token. |
| `GET /api/restaurants/` | Public | Search/filter restaurants. |
| `GET /api/restaurants/{restaurant_id}/menu` | Public | Read a restaurant menu. |
| `GET/PATCH /api/users/me` | Bearer token | Read/update profile and preferences. |
| `GET/PUT /api/users/me/default-address` | Bearer token | Read/save default delivery address. |
| `GET /api/cart/` | Bearer token | Read active cart. |
| `POST /api/cart/items` | Bearer token | Add a dish. |
| `PUT/DELETE /api/cart/items/{dish_id}` | Bearer token | Update quantity/remove item. |
| `POST /api/orders/preview` | Bearer token | Create preview and confirmation token. |
| `POST /api/orders/place` | Bearer token | Place order using preview token. |
| `GET /api/orders/{order_id}` | Bearer token | Read owned order status. |
| `POST /api/orders/{order_id}/cancel` | Bearer token | Cancel eligible owned order. |
| `POST /api/orders/{order_id}/simulate` | Bearer token | Demo status progression. |
| `POST /api/eval/token` | No existing token | Create evaluation user and issue a token. |
| `GET /health` | Public | Application-only health response. |

### Agent and MCP

- Agent: `POST /chat`, `GET /health`.
- MCP: Streamable HTTP endpoint `/mcp`; tools are invoked through MCP
  JSON-RPC methods such as `tools/list` and `tools/call`.
- The frontend uses `VITE_API_BASE_URL` for the commerce API and
  `VITE_AGENT_API_BASE_URL` for the Agent.
- MCP uses `TWIGGY_API_URL` as its commerce API base. The Agent uses
  `GENIE_MCP_SERVER_URL` for the MCP endpoint; the tool executor also accepts
  `GENIE_MCP_BASE_URL` as an override.

## 13. Deployment Architecture

`render.yaml` configures four Render web/static services and one PostgreSQL
database. All services target the `develop` branch. The three Python web
services and PostgreSQL resource use the `free` plan; the frontend is a
static site and has no compute plan.

| Resource | Render configuration |
| --- | --- |
| Backend | Python web service, `rootDir: backend`; installs `backend/requirements.txt`, starts `uvicorn app.main:app`, and has `/health` as health check. `DATABASE_URL` is mapped from the Blueprint PostgreSQL resource. |
| MCP | Python web service, `rootDir: mcp_server`; starts `app.server` with `MCP_HOST=0.0.0.0` and Render's port. `TWIGGY_API_URL` points to the backend service. No health-check path is configured. |
| Genie Agent | Python web service; starts `uvicorn genie_agent.app.main:app`; `/health` is configured. The Blueprint sets provider/model, timeout, history limit, CORS origins, and MCP URL. |
| Frontend | Static site, `rootDir: frontend`; runs `npm install && npm run build`, publishes `dist`, and receives the backend and Agent base URLs as Vite build variables. |
| PostgreSQL | Render PostgreSQL resource named `twiggy-genie-db`, configured with the `free` plan in Oregon; the backend receives its connection string through `DATABASE_URL`. |

The application URLs are configured through variables rather than embedded
here:

| Variable | Purpose |
| --- | --- |
| `DATABASE_URL` | Backend database connection; set from the Render PostgreSQL resource. |
| `TWIGGY_SECRET_KEY` | Backend token-signing key; Render generates a value. |
| `CORS_ORIGINS` | Allowed browser origins for backend and Agent. |
| `TWIGGY_API_URL` | MCP-to-backend base URL. |
| `MCP_HOST`, `MCP_PORT`, `HTTP_TIMEOUT_SECONDS` | MCP bind address, Render port, and backend request timeout. |
| `GENIE_MCP_SERVER_URL` | Agent's MCP Streamable HTTP URL, including `/mcp`. |
| `GENIE_LLM_PROVIDER`, `GENIE_LLM_MODEL`, `GENIE_LLM_API_KEY`, `GENIE_LLM_BASE_URL` | Agent provider/model configuration; an API key does not activate a provider implementation in current code. |
| `GENIE_REQUEST_TIMEOUT`, `GENIE_CONVERSATION_HISTORY_LIMIT` | Agent timeout and in-memory history limit. |
| `VITE_API_BASE_URL`, `VITE_AGENT_API_BASE_URL` | Frontend build-time commerce and Agent service URLs. |

Database initialization is not part of FastAPI startup. The Blueprint has an
`initialDeployHook` pointing to `python -m app.db.seed`; that script both
creates missing tables and merges restaurant/dish seed data, and Render
documents the hook as a one-time action after the first successful deploy.
There is no Alembic setup or recurring migration command. The Render
pre-deploy command is not an option for this free web service: Render's
[pre-deploy documentation](https://render.com/docs/deploys#pre-deploy-command)
limits it to paid web services, private services, and background workers.

The repository's `.env.example` warns that its free Render PostgreSQL plan
has a limited lifetime. The current live database's age, state, and effective
dashboard settings were not inspected.

## 14. Testing

### Automated test source

- **Backend:** `backend/tests/` covers authentication, protected routes,
  restaurant filters, menu reads, cart operations, profile/address behavior,
  order preview/placement/status, guardrails, and health. Its fixtures create
  a temporary SQLite database; they do not verify a live PostgreSQL instance.
- **Genie Agent:** `genie_agent/tests/` covers conversation continuity,
  multi-turn search, token forwarding, tool executor behavior, preview and
  confirmation cases, no-key response shape, and guardrail helper behavior.
  MCP calls are mocked in Agent orchestration tests.
- **MCP:** `mcp_server/tests/` contains three zero-length placeholder files;
  no executable assertions were present in them during inspection.
- **Frontend:** `frontend/package.json` has `dev`, `build`, and `preview`
  scripts, but no test script or frontend test suite.

Run suites with explicit paths from the repository root so pytest's
`testpaths = ["genie_agent/tests"]` setting does not hide the backend suite:

```sh
cd backend
python -m pytest tests
```

```sh
cd ..
python -m pytest genie_agent/tests
```

The backend requirements include pytest. The Agent requirements do not list
pytest or pytest-asyncio, although the tests use async pytest tests and the
root pytest configuration enables asyncio auto mode; install development
test tooling separately where needed. `npm run build` checks the frontend
build, not frontend behavior. No tests were run as part of writing this
document.

## 15. Known Limitations and Future Improvements

These are limitations visible in the current repository, not claims about
planned work:

1. **LLM completion is not implemented.** Provider settings exist, but the
   wrapper raises `NotImplementedError` when a key is configured. Render's
   provider/model settings are not evidence of a live model connection.
2. **Agent fallback is narrow.** It uses keyword matching; its add-to-cart
   handler does not invoke the MCP add tool. Its high-value `acknowledge`
   step is not recognized by the no-key intent classifier.
3. **Agent restrictions/sanitization are not runtime-enforced.** The Agent
   endpoint does not load profile preferences, and the helper functions for
   allergen safety and restaurant text sanitization are not called by the
   orchestration. Backend cart-add and placement checks are implemented.
4. **Conversation and pending-confirmation data are in memory.** Restarts
   lose them; multiple Agent instances do not share them.
5. **Order status is a demo workflow.** Status advancement is a manually
   invoked simulation. There is no live carrier tracking or delivery
   integration.
6. **Delivery values are estimates.** Distance uses Haversine geometry and a
   fixed speed/fee formula, not road routes or a maps service.
7. **Schema lifecycle is incomplete.** There are no migrations and the app
   does not initialize tables on startup. The one-time Render hook is also a
   data seeder.
8. **Order history is not listed in the API/UI.** The UI keeps the current
   order in component state; it does not provide a user's past-order list.
9. **Evaluation endpoint is public in code.** `POST /api/eval/token` creates
   a new evaluation user/address and has no authentication dependency.
10. **Dependency versions are partly floating.** Python requirements are
    mostly unpinned; the frontend manifest says `latest`, though its lockfile
    records resolved versions.
11. **Test coverage is not end-to-end.** Backend tests use SQLite, Agent tests
    mock MCP, MCP test files are empty, and there are no frontend tests.
12. **Agent trace display shape is mismatched.** The Agent returns
    `arguments`/`result`; the frontend trace component reads `input`/`output`,
    so it does not render the returned tool payloads.
13. **Preview state is not a frozen cart snapshot.** Quantity updates do not
    invalidate an unused confirmation, and placement recalculates using the
    current cart. A changed quantity can therefore differ from the preview.
14. **Default budget is stored, not enforced.** Signup/profile preserve the
    preference, but restaurant discovery and order validation do not use it.

Not verified from repository inspection: the exact environment overrides
currently set in Render, whether a deployed database contains the expected
schema/data, whether deployed services are healthy, or whether an external
LLM/Ollama host is available.

## 16. Local Development Setup

### Prerequisites

- Python 3.11 is the deployment target in `render.yaml`.
- Node.js and npm. The repository does not pin a Node.js runtime version;
  resolved frontend package versions are recorded in `frontend/package-lock.json`.
- A local SQLite database works without configuring `DATABASE_URL`; the
  backend chooses `backend/twiggy.db` by default.
- The repository dataset files under `dataset/twiggy_genie_v1/` are needed
  by the optional seed command.

The root `.env.example` documents environment variables, but it is not a
universal dotenv loader. The backend and MCP server read their process
environment. The Agent has a small loader for `genie_agent/.env`; Vite reads
frontend environment files from its project directory. Avoid committing
secrets.

### Start services

Start each service in a separate terminal.

1. **Backend** (from the repository root):

   ```sh
   cd backend
   python -m pip install -r requirements.txt
   ```

   To populate local restaurant/menu data, optionally run
   `python -m app.db.seed` from this directory. It creates missing tables and
   inserts or updates dataset rows; it is not schema-only. Then start the API:

   ```sh
   python -m uvicorn app.main:app --reload --port 8000
   ```

2. **MCP server**:

   ```sh
   cd mcp_server
   python -m pip install -r requirements.txt
   python -m app.server
   ```

   Defaults are `127.0.0.1:8001` and backend URL
   `http://127.0.0.1:8000`.

3. **Genie Agent** (run from the repository root):

   ```sh
   python -m pip install -r genie_agent/requirements.txt
   python -m uvicorn genie_agent.app.main:app --reload --port 8002
   ```

   Its default MCP URL is `http://127.0.0.1:8001/mcp`. With no
   `GENIE_LLM_API_KEY`, it uses deterministic fallback behavior.

4. **Frontend**:

   ```sh
   cd frontend
   npm install
   npm run dev
   ```

   Vite defaults to the local commerce API at port 8000 and Agent API at
   port 8002. Override with `VITE_API_BASE_URL` and
   `VITE_AGENT_API_BASE_URL` when needed.

Use the explicit pytest commands in [Testing](#14-testing). There is no
standalone schema-only CLI command in the repository.

## 17. Repository Structure

```text
.
├── backend/
│   ├── app/
│   │   ├── api/          # FastAPI routers
│   │   ├── core/         # Auth, dependencies, configuration
│   │   ├── db/           # SQLAlchemy setup and data seeder
│   │   ├── models/       # Ten SQLAlchemy tables
│   │   ├── schemas/      # Pydantic request/response schemas
│   │   ├── services/     # Commerce and delivery logic
│   │   └── utils/
│   ├── requirements.txt
│   └── tests/
├── dataset/
│   └── twiggy_genie_v1/  # JSON/CSV catalogue and intent samples
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── hooks/
│   │   ├── pages/
│   │   └── services/
│   ├── package.json
│   └── package-lock.json
├── genie_agent/
│   ├── app/              # Agent API, orchestration, guardrails, MCP client
│   ├── requirements.txt
│   └── tests/
├── mcp_server/
│   ├── app/
│   │   └── tools/        # FastMCP tools and backend HTTP client
│   ├── requirements.txt
│   └── tests/            # Empty placeholder files at inspection time
├── .env.example
├── pyproject.toml
└── render.yaml
```
