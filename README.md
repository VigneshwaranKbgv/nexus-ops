# NexusOps: Event-Driven Marketplace Operations Prototype

[![CI](https://github.com/VigneshwaranKbgv/nexus-ops/actions/workflows/ci.yml/badge.svg)](https://github.com/VigneshwaranKbgv/nexus-ops/actions/workflows/ci.yml)

**NexusOps** is a working prototype of an event-driven operations backend for an e-commerce platform (orders, inventory, churn risk). It shows one design idea end to end: keep money-moving logic **deterministic** and let AI agents only **propose** remedies that a human operator approves.

- **Ledger core (Java Spring Boot):** transactional orders, inventory and accounts. No AI in this path.
- **Intelligence engine (Python FastAPI):** consumes events from **Apache Kafka**, enriches them with churn-risk analytics, and runs a 3-agent remediation pipeline (Customer, Operations, Finance).
- **Human in the loop:** agent plans are queued as incidents and nothing executes until an operator approves.

> **Status:** prototype for learning and demonstration. It uses an in-memory H2 database and an embedded Kafka broker, so data resets on restart. See [Limitations](#limitations).

---

## 🏗️ Architectural Topology

```text
                                [ Asynchronous Event Bus ]
                                      Apache Kafka
                                    (KRaft Sandbox)
                                           ▲
                                           │ (Event Publish)
  ┌─────────────────────────┐              │              ┌─────────────────────────┐
  │   Enterprise Ledger     ├──────────────┘              │   Intelligence Engine   │
  │     (Java Spring)       │                             │     (Python FastAPI)    │
  │                         │◄────────────────────────────┤                         │
  │  - H2 In-Memory DB      │        (REST Query)         │  - Background Consumer  │
  │  - Transaction Safety   │                             │  - Churn Risk Analytics │
  │  - Atomic Schema        │                             │  - 3-Agent Pipeline     │
  └─────────────────────────┘                             └─────────────────────────┘
```

The system uses a **Zero-Install, Isolated Architecture** tailored specifically for local or sandboxed office execution:
*   **Database:** Local H2 database running in-memory with automatic schema instantiation.
*   **Stream Bus:** Programmatic, in-memory Embedded Kafka Broker auto-booted on Port `9092`.
*   **Decoupled Intelligence:** Python background thread capturing Kafka logs, running predictive analytics via REST queries, and executing agentic remedies.

---

## 🛠️ The 3-Agent Remediation Pipeline

When a supply delay occurs, the system triggers three specialized agents to collaborate on a plan:
1.  **`CustomerAgent`**: Identifies affected high-risk VIP accounts (Churn Risk > 70%) and recommends compensatory credit loyalty vouchers (e.g., $50).
2.  **`OperationsAgent`**: Recommends immediate alternative sourcing (e.g., localized Supplier B at a 20% price markup) to bypass shipping delays.
3.  **`FinanceAgent`**: Computes cost parameters vs. preserved Lifetime Value (LTV) to assess financial ROI (POSITIVE/NEGATIVE).

---

## 🔌 API Command Center & Verification

### 1. Spring Boot Ledger Services (Port `8085`)

*   **Retrieve Seeded Customers:**
    ```powershell
    Invoke-RestMethod -Uri "http://localhost:8085/api/ledger/accounts" -Method Get
    ```
*   **Retrieve Warehouse Inventory SKUs:**
    ```powershell
    Invoke-RestMethod -Uri "http://localhost:8085/api/ledger/inventory" -Method Get
    ```
*   **Place a Purchase Order:**
    ```powershell
    Invoke-RestMethod -Uri "http://localhost:8085/api/ledger/orders" -Method Post -ContentType "application/json" -Body '{"email":"vip_customer@gmail.com", "sku":"SKU-SEMICON-99", "quantity":2}'
    ```
*   **Simulate a Supplier Delay Event:**
    ```powershell
    Invoke-RestMethod -Uri "http://localhost:8085/api/ledger/supplier/delay?supplierId=spl_logitech_01&affectedSku=SKU-SEMICON-99&delayDays=14" -Method Post
    ```

### 2. FastAPI Operator Control Tower (Port `8000`)

*   **Fetch Active AI-Generated Plans:**
    ```powershell
    (Invoke-RestMethod -Uri "http://localhost:8000/api/operator/incidents" -Method Get) | ConvertTo-Json -Depth 5
    ```
*   **Execute Operator Approval Sign-Off:**
    ```powershell
    Invoke-RestMethod -Uri "http://localhost:8000/api/operator/approve?incident_id=inc_400_remedy" -Method Post
    ```

---

## 📂 Project Repository Structure

```text
Nexus Ops/
├── docker-compose.yml
├── ledger-core/                 # Java Spring Boot 2.7.x Core
│   ├── pom.xml
│   ├── mvnw.cmd                 # Zero-install Maven wrapper
│   └── src/main/java/com/nexusops/ledger/
│       ├── config/              # Embedded Kafka broker settings
│       ├── controller/          # Core Ledger REST APIs
│       ├── model/               # JPA schema entities (Account, Inventory, etc.)
│       └── service/             # Database seeders and Kafka publishers
└── intelligence-engine/         # Python FastAPI Service
    ├── main.py                  # API endpoints and background consumer
    ├── analytics.py             # Layer 2: Blast-radius enrichment calculator
    └── orchestrator.py          # Layer 3: 3-agent planning pipeline (rule-based)
```


---

## Limitations

- **Prototype storage and messaging.** H2 in memory plus an embedded Kafka broker (KRaft sandbox). Nothing persists across restarts. A real deployment would use PostgreSQL and a managed Kafka cluster.
- **Agents are plain Python rules, not LangGraph or an LLM yet.** `orchestrator.py` applies fixed business rules (for example a $50 voucher, a 20% supplier markup). `langgraph` and `google-generativeai` are listed in `requirements.txt` for the planned migration but are not used by the current code.
- **`docker-compose.yml` is ahead of the app.** It defines PostgreSQL and Kafka services, but the ledger currently runs on H2 and an embedded broker.
- **No authentication** on the ledger or operator APIs.
- **Small test suite.** Unit tests cover the order-placement rules in the ledger and the blast-radius and remediation logic in the intelligence engine. There are no integration tests against a live Kafka broker yet. See [Running the tests](#running-the-tests).

## Roadmap

- [ ] Point the ledger at the PostgreSQL and Kafka services already defined in `docker-compose.yml`
- [ ] Rebuild the 3-agent flow as a LangGraph `StateGraph`
- [ ] LLM-backed agents with schema-validated output and a fallback to the current rules
- [ ] Idempotent event consumers and a dead-letter topic
- [ ] Authentication and role-based access for the operator approval endpoint
- [ ] Integration tests against a real Kafka broker (Testcontainers)

## Running the tests

```bash
# Intelligence engine (Python)
cd intelligence-engine
pip install requests pytest
pytest -q

# Ledger core (Java 11 + Maven)
cd ledger-core
mvn test
```

Both suites also run in GitHub Actions on every push and pull request.
