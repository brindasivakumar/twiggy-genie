# Twiggy Genie – Project Structure & File Documentation

## 1. Project Overview

Twiggy Genie is an AI-powered food ordering assistant. It allows users to discover restaurants, explore menus, manage carts, place orders and track deliveries through natural-language conversations.

The project is organized into six major technical areas:

1. Backend – Business logic, authentication, database and commerce APIs.
2. MCP Server – Exposes commerce capabilities through MCP tools.
3. Genie Agent – Understands user requests and coordinates tools.
4. Frontend – Provides the chat and ordering interface.
5. Database – Stores application data.
6. Dataset & Evaluations – Provides sample data and measures system quality.

## 2. Root Directory Structure

```text
Twiggy/
│
├── backend/
├── database/
├── dataset/
├── docs/
├── evaluations/
├── frontend/
├── genie_agent/
├── mcp_server/
│
├── .env.example
├── .gitignore
├── README.md
├── PROJECT_STRUCTURE.md
└── requirements.txt
```

| File / Folder | Purpose |
|---|---|
| backend/ | Backend API and business logic. |
| database/ | Database schema and migration files. |
| dataset/ | Restaurant, dish and user-intent datasets. |
| docs/ | Technical and architectural documentation. |
| evaluations/ | Automated evaluation scenarios and metrics. |
| frontend/ | React-based user interface. |
| genie_agent/ | AI agent, prompts, conversation and guardrails. |
| mcp_server/ | MCP server and its tools. |
| .env.example | Template for required environment variables. |
| .gitignore | Specifies files Git should ignore. |
| README.md | Main project introduction and setup guide. |
| PROJECT_STRUCTURE.md | Complete project folder and file reference. |
| requirements.txt | Root-level Python dependency configuration, if needed. |

## 3. Backend – `backend/`

**Responsibility:** Handles application APIs, authentication, database operations and food-ordering business logic.

```text
backend/
│
├── app/
│   ├── main.py
│   ├── api/
│   ├── core/
│   ├── db/
│   ├── models/
│   ├── schemas/
│   ├── services/
│   └── utils/
│
├── tests/
├── .venv/
├── README.md
└── requirements.txt
```

### 3.1 Application Entry Point – `app/`

| File | Purpose |
|---|---|
| main.py | Creates the FastAPI application and registers application-level configuration and routers. |
| __init__.py | Marks the application directory as a Python package. |

### 3.2 API Layer – `app/api/`

**Responsibility:** Defines HTTP endpoints and handles incoming API requests.

| File | Purpose |
|---|---|
| auth.py | Signup, login and user authentication endpoints. |
| cart.py | Cart viewing and modification endpoints. |
| eval.py | Evaluation-specific token or user-profile endpoint. |
| menu.py | Restaurant menu and dish endpoints. |
| orders.py | Order preview, placement, cancellation and tracking endpoints. |
| restaurants.py | Restaurant discovery and search endpoints. |
| __init__.py | Package initialization. |

### 3.3 Core – `app/core/`

**Responsibility:** Shared application configuration, authentication dependencies and security utilities.

| File | Purpose |
|---|---|
| config.py | Environment-based application settings. |
| dependencies.py | Shared FastAPI dependencies, such as database sessions and authenticated-user access. |
| security.py | Token handling, password security and authentication-related utilities. |
| __init__.py | Package initialization. |

### 3.4 Database Layer – `app/db/`

| File | Purpose |
|---|---|
| database.py | Database connection, engine and session management. |
| seed.py | Loads initial or sample data into the database. |
| __init__.py | Package initialization. |

### 3.5 Models – `app/models/`

**Responsibility:** Defines database entities and their relationships.

| File | Purpose |
|---|---|
| cart.py | Shopping cart and cart-item entities. |
| confirmation.py | Order confirmation records and confirmation-token information. |
| dish.py | Dish and menu-item entities. |
| order.py | Order and order-item entities. |
| restaurant.py | Restaurant entities. |
| user.py | User accounts and profile entities. |
| __init__.py | Package initialization and model exports. |

### 3.6 Schemas – `app/schemas/`

**Responsibility:** Defines request and response validation structures using Pydantic.

| File | Purpose |
|---|---|
| auth.py | Authentication request and response schemas. |
| cart.py | Cart request and response schemas. |
| dish.py | Dish and menu response schemas. |
| order.py | Order request and response schemas. |
| restaurant.py | Restaurant request and response schemas. |
| __init__.py | Package initialization. |

### 3.7 Services – `app/services/`

**Responsibility:** Contains reusable business logic, separate from HTTP endpoints.

| File | Purpose |
|---|---|
| auth_service.py | Registration, login and user authentication logic. |
| cart_service.py | Cart creation, retrieval and modification logic. |
| delivery_service.py | Delivery distance and ETA calculations. |
| menu_service.py | Menu retrieval and dish-related operations. |
| order_service.py | Order preview, confirmation and order lifecycle logic. |
| restaurant_service.py | Restaurant discovery and filtering logic. |
| __init__.py | Package initialization. |

### 3.8 Utilities – `app/utils/`

| File | Purpose |
|---|---|
| distance.py | Distance calculation helpers used for delivery estimates. |
| __init__.py | Package initialization. |

### 3.9 Backend Tests – `backend/tests/`

| File | Purpose |
|---|---|
| test_auth.py | Authentication test cases. |
| test_cart.py | Cart operations test cases. |
| test_guardrails.py | Backend safety and ordering-constraint test cases. |
| test_health.py | Application health endpoint test. |
| test_menu.py | Menu API test cases. |
| test_orders.py | Order lifecycle and confirmation test cases. |
| test_restaurants.py | Restaurant API test cases. |
| __init__.py | Test package initialization. |

### 3.10 Backend Supporting Files

| File / Folder | Purpose |
|---|---|
| .venv/ | Local Python virtual environment. Must not be committed to Git. |
| README.md | Backend-specific setup and development instructions. |
| requirements.txt | Backend Python dependencies. |

## 4. Database – `database/`

**Responsibility:** Maintains database design and schema evolution.

```text
database/
├── README.md
├── schema.sql
└── migrations/
    └── .gitkeep
```

| File | Purpose |
|---|---|
| README.md | Database setup and documentation. |
| schema.sql | SQL definitions for database tables, relationships and constraints. |
| migrations/ | Stores database migration scripts. |
| .gitkeep | Keeps the otherwise empty migrations directory in Git. |

## 5. Dataset – `dataset/`

**Responsibility:** Stores the food-ordering dataset used by the application and evaluation system.

```text
dataset/
├── DATASET_INSPECTION.md
└── twiggy_genie_v1/
    ├── restaurants.json
    ├── restaurants.csv
    ├── dishes.json
    ├── dishes.csv
    ├── intents.json
    └── README.md
```

| File | Purpose |
|---|---|
| DATASET_INSPECTION.md | Records dataset validation and inspection results. |
| restaurants.json | Restaurant information in JSON format. |
| restaurants.csv | Restaurant information in CSV format. |
| dishes.json | Dish and menu information in JSON format. |
| dishes.csv | Dish and menu information in CSV format. |
| intents.json | Sample natural-language user requests and intents. |
| README.md | Dataset description, format, fields and usage instructions. |

## 6. Technical Documentation – `docs/`

**Responsibility:** Maintains technical documentation for developers and reviewers.

| File | Purpose |
|---|---|
| agent_workflow.md | Explains how the AI agent understands requests and calls tools. |
| api_documentation.md | Documents backend API endpoints, parameters and responses. |
| architecture.md | Explains system architecture and component communication. |
| mcp_documentation.md | Documents MCP server setup, authentication and available tools. |
| walkthrough.md | Provides a project demonstration and technical walkthrough guide. |

## 7. Evaluations – `evaluations/`

**Responsibility:** Measures the correctness, reliability and performance of the complete application.

```text
evaluations/
├── metrics.py
├── README.md
├── run_evaluations.py
│
├── results/
│   └── evaluation_report.md
│
└── test_cases/
    └── sample_intents.json
```

| File | Purpose |
|---|---|
| metrics.py | Calculates evaluation metrics such as success rate, latency and tool usage. |
| README.md | Explains evaluation methodology and execution instructions. |
| run_evaluations.py | Runs end-to-end evaluation scenarios. |
| results/evaluation_report.md | Stores evaluation results and analysis. |
| test_cases/sample_intents.json | Contains sample requests used for agent evaluations. |

## 8. Frontend – `frontend/`

**Responsibility:** Provides the user-facing web application.

```text
frontend/
├── index.html
├── package.json
├── vite.config.js
│
├── public/
│
└── src/
    ├── App.jsx
    ├── index.css
    ├── main.jsx
    │
    ├── assets/
    ├── components/
    ├── hooks/
    ├── pages/
    └── services/
```

### 8.1 Frontend Root Files

| File | Purpose |
|---|---|
| index.html | Main HTML document loaded by the browser. |
| package.json | Frontend dependencies and npm scripts. |
| vite.config.js | Vite development and build configuration. |

### 8.2 Source Files – `src/`

| File | Purpose |
|---|---|
| App.jsx | Root React application component. |
| main.jsx | React application entry point. |
| index.css | Global application styling. |

### 8.3 Components – `src/components/`

| File | Purpose |
|---|---|
| CartPanel.jsx | Displays cart contents and totals. |
| ChatMessage.jsx | Renders individual chat messages. |
| ChatWindow.jsx | Displays the conversation interface. |
| OrderTracker.jsx | Displays order progress and delivery status. |
| RestaurantCard.jsx | Displays restaurant details in the discovery interface. |
| ToolCallTrace.jsx | Shows agent tool calls and their results. |

### 8.4 Hooks – `src/hooks/`

| File | Purpose |
|---|---|
| useChat.js | Manages chat state, messages and interaction logic. |

### 8.5 Pages – `src/pages/`

| File | Purpose |
|---|---|
| GenieChat.jsx | Main AI food-ordering chat page. |
| Login.jsx | User login page. |
| Signup.jsx | User registration page. |

### 8.6 Services – `src/services/`

| File | Purpose |
|---|---|
| agent.js | Communicates with the Genie agent service. |
| api.js | Handles HTTP communication with backend APIs. |

### 8.7 Supporting Directories

| Directory / File | Purpose |
|---|---|
| public/ | Static files served directly by the frontend. |
| public/.gitkeep | Preserves an empty public directory. |
| assets/ | Images, icons and other frontend assets. |
| assets/.gitkeep | Preserves an empty assets directory. |

## 9. Genie Agent – `genie_agent/`

**Responsibility:** Understands natural-language requests, manages conversations, decides when to call tools and enforces agent-level guardrails.

```text
genie_agent/
├── README.md
├── requirements.txt
│
├── app/
│   ├── agent.py
│   ├── config.py
│   ├── conversation.py
│   ├── guardrails.py
│   ├── llm.py
│   ├── prompts.py
│   ├── tool_executor.py
│   └── __init__.py
│
└── tests/
    ├── test_agent.py
    ├── test_agent_guardrails.py
    └── test_conversation.py
```

### 9.1 Agent Application Files

| File | Purpose |
|---|---|
| agent.py | Main agent orchestration and decision-making. |
| config.py | Agent configuration and environment settings. |
| conversation.py | Maintains conversation history and multi-turn context. |
| guardrails.py | Enforces dietary restrictions, allergen rules and confirmation requirements. |
| llm.py | Integrates with the selected language model provider. |
| prompts.py | Stores system prompts and task-specific instructions. |
| tool_executor.py | Executes MCP tools and processes their results. |
| __init__.py | Package initialization. |

### 9.2 Agent Tests

| File | Purpose |
|---|---|
| test_agent.py | Tests agent responses and orchestration. |
| test_agent_guardrails.py | Tests agent-level safety and restriction handling. |
| test_conversation.py | Tests multi-turn conversation behaviour. |

### 9.3 Supporting Files

| File | Purpose |
|---|---|
| README.md | Agent setup and architecture documentation. |
| requirements.txt | Agent-specific Python dependencies. |

## 10. MCP Server – `mcp_server/`

**Responsibility:** Exposes Twiggy commerce operations as typed MCP tools so that compatible AI clients can interact with the application.

```text
mcp_server/
├── README.md
├── requirements.txt
│
├── app/
│   ├── auth.py
│   ├── config.py
│   ├── server.py
│   └── tools/
│
└── tests/
```

### 10.1 MCP Application Files

| File | Purpose |
|---|---|
| auth.py | Validates bearer tokens and identifies the requesting user. |
| config.py | MCP server configuration. |
| server.py | Creates the MCP server and registers available tools. |
| __init__.py | Package initialization. |

### 10.2 MCP Tools – `app/tools/`

| File | Tool Name | Purpose |
|---|---|---|
| search_restaurants.py | search_restaurants | Searches restaurants using user preferences and filters. |
| get_menu.py | get_menu | Retrieves a restaurant's menu. |
| add_to_cart.py | add_to_cart | Adds dishes to the user's cart. |
| view_cart.py | view_cart | Retrieves the current user's cart. |
| preview_order.py | preview_order | Previews the order and generates a confirmation ID. |
| place_order.py | place_order | Places an order using a valid confirmation ID. |
| track_order.py | track_order | Retrieves order status and delivery progress. |
| cancel_order.py | cancel_order | Cancels an eligible order. |
| client.py | Internal client | Provides communication with the backend commerce API. |
| __init__.py | Package initialization | Initializes the tools package. |

### 10.3 MCP Tests

| File | Purpose |
|---|---|
| test_confirmation.py | Tests order confirmation enforcement. |
| test_mcp_auth.py | Tests MCP bearer-token authentication. |
| test_mcp_tools.py | Tests MCP tool registration and execution. |

### 10.4 Supporting Files

| File | Purpose |
|---|---|
| README.md | MCP server setup and integration documentation. |
| requirements.txt | MCP-specific Python dependencies. |

## 11. High-Level System Communication

The intended request flow is:

```text
             USER
               |
               v
        REACT FRONTEND
               |
               v
          GENIE AGENT
               |
               v
           MCP SERVER
               |
               v
         BACKEND API
               |
               v
           DATABASE
```

The frontend sends natural-language requests to the Genie Agent.

The agent interprets the request and selects the appropriate MCP tools.

The MCP server authenticates the user and communicates with the Backend API.

The backend executes business rules and database operations.

Results travel back through the MCP server and agent to the frontend.

## 12. Important Development Rules

1. Keep API endpoint definitions in `backend/app/api/`.
2. Keep business logic in `backend/app/services/`.
3. Keep database entities in `backend/app/models/`.
4. Keep request and response validation in `backend/app/schemas/`.
5. Keep agent instructions in `genie_agent/app/prompts.py`.
6. Keep agent safety checks in `genie_agent/app/guardrails.py`.
7. Keep MCP tool definitions in `mcp_server/app/tools/`.
8. Keep React reusable components in `frontend/src/components/`.
9. Add automated tests alongside the appropriate component's test directory.
10. Never commit `.env`, `.venv`, `node_modules`, `__pycache__` or generated build files.
11. Update this document whenever the project structure changes.
12. Do not duplicate business logic between the agent, MCP server and backend. The backend remains the authority for commerce rules and data validation.

## 13. Documentation Maintenance

This document describes the current project inventory and the intended responsibility of each file.

During the rebuild:
- Files may be renamed or removed.
- New modules and tests may be introduced.
- The architecture may be refined.
- This document must be updated to reflect the final implementation.

**Last updated:** 26 December 2026  
**Project:** Twiggy Genie  
**Branch:** develop
