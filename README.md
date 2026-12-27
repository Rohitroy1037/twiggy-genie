# Twiggy Genie – AI-Powered Food Ordering Assistant

Twiggy Genie is an AI-powered food ordering assistant that helps users discover restaurants, explore menus, manage their carts, and place food orders through natural conversations.

Instead of navigating multiple pages or manually searching through restaurant menus, users can simply tell Genie what they are looking for. The assistant understands their preferences, dietary requirements, allergies, and budget to provide relevant food recommendations.

The project combines conversational AI, backend APIs, and the Model Context Protocol (MCP) to create a more convenient and interactive food-ordering experience.

## Key Features

- **Conversational Food Discovery:** Find restaurants and food items using natural language.
- **Personalized Recommendations:** Get suggestions based on dietary preferences, allergies, location, and budget.
- **Restaurant Menu Exploration:** View restaurant menus with food prices, ratings, and available dietary information.
- **Dietary and Allergen Awareness:** Filter food recommendations according to vegetarian preferences and known allergens.
- **Smart Cart Management:** Add, update, remove, and view items in the shopping cart.
- **Order Preview:** Review order items, quantities, delivery address, estimated delivery time, and total amount before checkout.
- **Secure Order Confirmation:** Orders are placed only after explicit user confirmation. Additional confirmation is required for orders above ₹2,000.
- **Order Tracking:** Check the current status of placed orders.
- **Order Cancellation:** Cancel eligible orders through the assistant.
- **MCP Integration:** Expose food-ordering capabilities through MCP tools so compatible AI clients can interact with the system.

## Technology Stack

| Component        | Technologies                                 |
| ---------------- | -------------------------------------------- |
| Frontend        | Vercel        | https://twiggy-genie-rohitroy1037s-projects.vercel.app/ |
| Backend          | Python, FastAPI                              |
| AI Agent         | Groq LLM                                     |
| Tool Integration | Model Context Protocol (MCP)                 |
| MCP Transport    | Streamable HTTP                              |
| Database         | MongoDB Atlas                                |
| Authentication   | JWT                                          |
| Deployment       | Vercel, Render                               |
| Testing          | Pytest, Mongomock, Custom Evaluation Scripts |

## System Architecture

Twiggy Genie follows a modular architecture in which the frontend, backend API, AI agent, MCP server, and database work together.

```text
                 User
                  |
                  v
          Next.js Frontend
             (Vercel)
                  |
                  v
           FastAPI Backend
              (Render)
                  |
                  v
            Genie AI Agent
               (Groq)
                  |
                  v
             MCP Server
       (Streamable HTTP / Render)
                  |
                  v
             MongoDB Atlas
```

The frontend also communicates directly with the REST API for operations such as cart management, order previews, order confirmation, and order tracking.

### How It Works

1. The user sends a food-related request through the frontend or a compatible MCP client.
2. The FastAPI backend receives the request and passes it to the Genie AI agent.
3. The AI agent understands the user's intent and determines which tools are required.
4. The MCP server executes the selected operations, such as restaurant discovery, menu retrieval, or cart management.
5. MongoDB Atlas stores and retrieves user, restaurant, cart, and order information.
6. The agent processes the tool results and generates a conversational response.
7. The user can review the available options and proceed with the ordering process.

## MCP Tools

Twiggy Genie provides eight MCP tools that allow compatible AI clients to interact with its food-ordering functionality.

| Tool                 | Purpose                                            |
| -------------------- | -------------------------------------------------- |
| `search_restaurants` | Search for restaurants based on user requirements. |
| `get_menu`           | Retrieve the menu of a selected restaurant.        |
| `add_to_cart`        | Add items to the cart or remove existing items.    |
| `view_cart`          | Retrieve the current cart details.                 |
| `preview_order`      | Generate an order summary before checkout.         |
| `place_order`        | Place an order after the required confirmation.    |
| `track_order`        | Retrieve the status of an existing order.          |
| `cancel_order`       | Cancel an eligible order.                          |

**MCP endpoint:** `/mcp`

**Authentication:** Bearer token authentication is required when calling MCP tools.

Example:

```http
Authorization: Bearer <YOUR_ACCESS_TOKEN>
```

## Project Structure

The project is organized into separate frontend and backend applications.

```text
twiggy-genie-complete/
│
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── mcp_server.py
│   │   ├── database/
│   │   ├── endpoints/
│   │   ├── services/
│   │   └── ...
│   │
│   ├── tests/
│   ├── evaluations/
│   ├── .env.example
│   ├── requirements.txt
│   └── evaluate_intents.py
│
├── frontend/
│   ├── app/
│   ├── public/
│   ├── package.json
│   └── ...
│
├── import_data.py
└── README.md
```

*Note: This is a high-level overview. Individual files and folders may vary depending on the latest project changes.*

## Getting Started

Follow these steps to run Twiggy Genie locally.

### Prerequisites

Make sure the following are installed:

- Python 3.10 or later
- Node.js and npm
- MongoDB Atlas account
- Groq API key
- Git

### 1. Clone the Repository

```bash
git clone <YOUR_GITHUB_REPOSITORY_URL>
cd twiggy-genie-complete
```

### 2. Configure Environment Variables

Navigate to the backend directory:

```bash
cd backend
```

Create your `.env` file using the provided example:

```bash
copy .env.example .env
```

Add the required configuration values to `backend/.env`.

These may include:

- MongoDB connection string
- JWT secret and algorithm
- Groq API key
- Other backend configuration values

**Important:** Never commit your `.env` file, API keys, JWT secrets, or database credentials to GitHub.

### 3. Install Backend Dependencies

```bash
pip install -r requirements.txt
```

### 4. Import Dataset

From the project root, run:

```bash
python import_data.py
```

This script imports the required project data into MongoDB.

Make sure your MongoDB connection is configured correctly before running it.

### 5. Start the FastAPI Backend

From the `backend` directory:

```bash
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

The backend will be available at:

```text
http://127.0.0.1:8000
```

Interactive API documentation:

```text
http://127.0.0.1:8000/docs
```

### 6. Start the MCP Server

Open another terminal, navigate to the backend directory, and run:

```bash
python -m app.mcp_server
```

The MCP server uses Streamable HTTP for communication with compatible clients.

### 7. Start the Frontend

Open another terminal:

```bash
cd frontend
npm install
npm run dev
```

Open the application in your browser:

```text
http://localhost:3000
```

You should now be able to interact with Twiggy Genie locally.

## REST API Endpoints

The FastAPI backend provides REST endpoints for authentication, user profiles, restaurant discovery, cart management, and order operations.

| Method | Endpoint                     | Description                                |
| ------ | ---------------------------- | ------------------------------------------ |
| POST   | `/api/auth/signup` | Create an account with a hashed password and saved food preferences. |
| POST   | `/api/auth/login` | Authenticate an existing account and issue a JWT. |
| POST   | `/api/eval/token`            | Generate an evaluation access token.       |
| GET    | `/api/profile/me`            | Retrieve the authenticated user's profile. |
| GET    | `/api/restaurants`           | Retrieve available restaurants.            |
| GET    | `/api/restaurants/{id}/menu` | Retrieve a restaurant's menu.              |
| GET    | `/api/cart`                  | Retrieve the user's cart.                  |
| POST   | `/api/orders/preview`        | Generate an order preview.                 |
| POST   | `/api/orders/confirm-high-value` | Record the separate second confirmation for orders above ₹2,000. |
| POST   | `/api/orders/place`          | Place an order using the preview ID and, when required, second-confirmation token. |
| GET    | `/api/orders/{id}`           | Retrieve order details.                    |
| POST   | `/api/orders/{id}/cancel`    | Request order cancellation.                |
| POST   | `/api/genie/chat`            | Send a conversational request to Genie.    |

For the complete request and response schemas, use the interactive Swagger documentation at `/docs`.

## Security and Business Rules

Several checks are implemented to make the ordering process more reliable.

- User authentication is handled using JWT-based tokens. Email/password signup and login are available at `/api/auth/signup` and `/api/auth/login`.
- Passwords are stored as Argon2 hashes; plaintext passwords are never returned by the API. Email addresses are normalized and unique.
- User-specific operations are restricted to the authenticated user.
- Restaurant and menu information is retrieved from the database rather than invented by the AI agent.
- Dietary preferences and known allergens are considered during food recommendations.
- The assistant must retrieve menu information before recommending actual menu items.
- An order preview is required before placing an order.
- Explicit user confirmation is required before an order is placed.
- Orders exceeding ₹2,000 require a separate authenticated confirmation request. The server issues a short-lived, user-bound token, which is required to place the order; a client-supplied boolean is not accepted as proof of the second confirmation.
- The API runs an automatic order-status simulator. By default, it advances an eligible order one lifecycle stage after 30 seconds, checking every 15 seconds. Configure `ORDER_STATUS_STEP_SECONDS` and `ORDER_SIMULATOR_INTERVAL_SECONDS` to change these intervals. Customers cannot directly set their own order status.
- Cart operations validate item quantities and prices.
- Negative item quantities are rejected, while quantity `0` is used to remove an item.
- Order operations include ownership checks to prevent users from accessing other users' orders.

These rules are designed to reduce incorrect recommendations, accidental orders, and unauthorized operations.

## Continuous Integration

GitHub Actions runs the backend offline regression suites for pushes and pull requests. The workflow uses a test-only MongoDB mock and scripted LLM; it does not call Groq or MongoDB Atlas.

The same checks can be run locally from `backend/`:

```powershell
python -m tests.test_order_regression
python -m tests.test_offline
```

## Testing and Evaluation

Testing is an important part of the project because an AI food-ordering assistant needs to handle more than just simple conversations.

The project includes offline checks, API tests, and an intent-based evaluation script.

### Offline Tests

Install the required testing dependency:

```bash
pip install mongomock
```

Run the focused authentication tests and offline checks:

```bash
python -m pytest -q tests/test_auth.py
python -m tests.test_order_regression
python -m tests.test_offline
python -m pytest -q tests/test_evaluator.py
python -m pytest -q tests/test_genie_agent_integration.py
python -m pytest -q tests/test_genie_agent_menu_integration.py tests/test_genie_agent_safety.py
```

### Intent-Based Evaluation

Run the final evaluation:

```bash
python evaluate_intents.py --run final
```

The evaluation script supports resuming execution after rate limits, allowing previously completed work to be retained.

To re-score the latest saved 40-intent run with the current evaluation rules without making any Groq/API calls, run:

```bash
python evaluate_intents.py --rescore
```

Use `--source path/to/results.json` to select another saved results file. The rescored report is saved in `evaluations/runs/rescored/`.

### Fresh live 40-intent evaluation

After deploying the API and MCP services, open **GitHub → Actions → Live 40-intent evaluation → Run workflow**. Enter the public HTTPS Render API URL, use a new run name such as `fresh-40`, and leave the delay at 20 seconds unless the Groq account requires a longer interval. Leave intent IDs blank to run all 40 intents. The workflow checks `/health`, creates an isolated evaluation user, and sends each intent to the deployed authenticated `/api/genie/chat` endpoint. The API executes Groq and the remote MCP server using its Render environment, so no Groq API key is needed in GitHub Actions. The full report is uploaded as an artifact.

Evaluation reports are saved in:

```text
evaluations/runs/final/
```

### Evaluation Results

The latest offline re-score of the saved 40-intent run was generated on 2026-12-27. It records **25 PASS, 1 FAIL, and 14 NOT_VERIFIABLE (62.5% verified task success)**, with a **98.04% check pass rate**. This is a historical baseline, not a fresh evaluation of the current main branch.\n\nThe first live run against the deployed API was blocked by Groq's organization-level `429 Too Many Requests` limit (`100/100` RPD); it recorded 0 evaluated intents. A fresh retry is scheduled for 2026-12-27 at 12:05 UTC. The production log reported that the next request would become available in 14m24s at 11:38:22 UTC; this is a rolling quota recovery, not proof that all 40 intents can run immediately. The live workflow stops on HTTP 429 and preserves partial results, so the run must be checked for at least 25 completed intents. Do not treat the offline baseline as the live result.

The re-score is produced by `python evaluate_intents.py --rescore` and is uploaded as the `twiggy-genie-rescored-evaluation` GitHub Actions artifact. The remaining failed and unverifiable intents must be reviewed, then all 40 intents must be run again against the latest deployed backend before submission. Do not treat the 98.04% check pass rate as task success: the verified task success rate in this baseline is 62.5%.

## Deployment

The intended deployment architecture separates the frontend, backend API, and MCP server.

### Required production environment configuration

- Render API service: set `MONGO_URI`, `JWT_SECRET`, `GROQ_API_KEY`, `MCP_URL`, and `FRONTEND_ORIGINS`.

### Groq model fallback and request efficiency

The API uses `MODEL_NAME` as its primary Groq chat model (default: `openai/gpt-oss-20b`). If Groq returns HTTP 429, the agent skips that model for the provider-supplied retry window and tries the next configured model. The default fallback order is:

1. `openai/gpt-oss-120b`
2. `qwen/qwen3.8-27b`

Optional Render environment variables:

- `MODEL_NAME=openai/gpt-oss-20b`
- `MODEL_FALLBACKS=openai/gpt-oss-120b,qwen/qwen3.8-27b`

The Groq SDK's automatic retries are disabled so a rate-limited request does not silently repeat before fallback. Only HTTP 429 triggers model fallback; authentication, validation, tool, and other provider errors are surfaced normally. The fallback models use the same Groq organization/API key and therefore have their own model-specific limits; this is resilience across model quotas, not unlimited capacity.

Ordering safeguards remain application-controlled: the model cannot call `place_order` directly, preview and explicit confirmation are still required, and orders above Rs 2000 still require the separate second confirmation. Diet/allergen filtering and menu verification are unchanged.
- Render MCP service: set the same `MONGO_URI` and `JWT_SECRET` as the API service.
- `MCP_URL` on the API service must point to the deployed MCP service's `/mcp` endpoint.
- `FRONTEND_ORIGINS` must contain the deployed Vercel origin (comma-separated if more than one).
- Vercel frontend: set `NEXT_PUBLIC_API_URL` to the deployed FastAPI service origin.

Never commit production secrets to the repository. The Render blueprint intentionally declares secret values as unsynchronized environment variables; configure them in the Render dashboard after creating the services.

| Component       | Platform      | Deployment URL            |
| --------------- | ------------- | ------------------------- |
| Frontend        | Vercel        | https://twiggy-genie-rohitroy1037s-projects.vercel.app/ |
| FastAPI Backend | Render        | https://twiggy-genie-api-b9pn.onrender.com |
| MCP Server      | Render        | https://twiggy-genie-mcp-tk32.onrender.com/mcp |
| Database        | MongoDB Atlas | Managed database          |

Production frontend and backend deployment URLs are now recorded above. The frontend returns HTTP 200; the API and MCP services are live on Render, and the API has successfully established Streamable HTTP MCP sessions and invoked tools.


## Test login and environment setup

There are no shared production demo credentials committed to this repository. Create your own account through the application's sign-up flow using a test email address and a password you control. Choose a diet, allergen list, city and budget for that test account. Then sign in with the same credentials. Do not publish real user credentials in this README, issue tracker, screenshots or source control.

Environment variable templates are provided at:

- `backend/.env.example` — MongoDB, JWT, Groq, MCP, CORS and evaluation configuration.
- `frontend/.env.example` — frontend API base URL.

Copy the relevant example file to an untracked `.env` file for local development and replace placeholders with your own values. Production secrets are configured in Render/Vercel environment settings, not in Git. Never use the example placeholders as real credentials.

## AI usage log

AI assistance was used during development for implementation support, debugging, test design, documentation and review. The application uses a Groq-hosted language model at runtime for conversational intent interpretation and tool selection. The model interacts with the application through the defined MCP tools; database-backed services remain responsible for retrieving menu data and validating cart/order operations.

Examples of AI-assisted development work included:
- Reviewing and debugging FastAPI, MCP and Next.js integration.
- Improving tool selection, multi-turn menu context handling and model rate-limit fallback.
- Drafting and refining automated regression tests and project documentation.

AI-generated suggestions were reviewed and integrated into the codebase; automated tests and production smoke checks were used to validate important workflows. AI assistance does not replace the application's deterministic authorization, dietary/allergen, budget, preview and order-confirmation checks.

## Current Limitations

The following limitations are relevant to the current implementation:

1. **MCP Tool Authentication:** MCP tool listing is available without a token, but calling a tool requires authentication.
2. **Simulated Order Tracking:** Order status advances automatically through a timed demo lifecycle; this is not a live restaurant or courier integration.
3. **ETA Estimation:** When precise delivery-location information is unavailable, estimated delivery time uses city-centre coordinates.
4. **Budget Validation:** Orders exceeding the user's saved budget are rejected, including group orders.
5. **Allergen Information:** Allergen filtering depends on the information available in the dataset. The system cannot guarantee the absence of cross-contamination.
6. **Evaluation Scope:** The current intent evaluation uses single-turn test cases and does not fully represent every possible multi-turn conversation.

## Future Improvements

Some areas that can be improved in future versions include:

- Live restaurant availability and courier-integrated order status updates.
- More accurate delivery-time estimation using actual delivery coordinates.
- Improved handling of multi-turn conversations and contextual follow-up questions.
- Better allergen verification and cross-contamination information.
- Support for group ordering and shared carts.
- Payment gateway integration.
- More extensive automated testing and evaluation.
- Improved monitoring, logging, and production deployment practices.

## Production smoke test (2026-12-27)

The deployed Vercel origin successfully passed API CORS preflight. Real email/password signup and login succeeded. The authenticated production MCP walkthrough exercised all eight tools.

- Standard order: ₹409, previewed, placed, tracked, cancelled; cart empty afterwards.
- High-value order: ₹2,045, blocked without the second confirmation, accepted after the authenticated confirmation endpoint issued the second token, tracked, and cancelled; cart empty afterwards.
- Both orders used isolated smoke-test accounts and were cancelled after verification.

[View the successful production smoke run and JSON artifact](https://github.com/Rohitroy1037/twiggy-genie/actions/runs/52101386902).

## Submission Checklist

Before submitting or deploying the project, verify each item against the current deployment and latest code.

- [x] Local order regression suite passed on the current code.
- [x] Local offline API and MCP assertions passed on the current code.
- [x] Exactly eight MCP tools are registered; high-value confirmation remains an internal authenticated service.
- [x] Email/password signup and login endpoints are implemented with password hashing.
- [x] Evaluator, Genie safety, menu-integration, and agent fallback regression tests pass in GitHub Actions.
- [x] Offline re-scoring of the latest saved 40-intent run is automated in GitHub Actions.
- [x] Verify production environment variables and secret handling: required keys are configured in Render, runtime connectivity/authentication passed, and secret values remain outside Git.
- [x] Verify the deployed FastAPI health endpoint (HTTP 200).
- [x] Verify remote MCP authentication and execute all eight tools using real signup/login JWTs.
- [x] Verify frontend-to-backend communication using the stable Vercel production origin, CORS preflight, and production signup/login endpoints.
- [ ] Complete a fresh 40-intent evaluation against the latest code and review failures.
- [x] Add verified production deployment URLs.
- [x] Complete a production end-to-end walkthrough: signup, login, restaurant search, menu, cart, preview, standard order, high-value second confirmation, tracking, cancellation, and cart cleanup.

## Conclusion

Twiggy Genie demonstrates how conversational AI and the Model Context Protocol can be combined to build a practical food-ordering application.

The goal is to make food discovery and ordering more natural by allowing users to communicate their requirements instead of navigating through a traditional ordering interface.

By combining an AI agent, MCP tools, REST APIs, and MongoDB, the project provides a foundation for building more intelligent and interactive ordering experiences.

---

**Project:** Twiggy Genie
**Category:** AI / Generative AI / Full-Stack Development / MCP
**Status:** Deployed to Vercel and Render; production auth/CORS and order lifecycle verified; fresh live 40-intent evaluation pending Groq RPD capacity
**Repository:** https://github.com/Rohitroy1037/twiggy-genie
