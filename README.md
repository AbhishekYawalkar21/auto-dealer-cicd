# Auto Dealer CI/CD & Cloud Deployment

A production-grade Continuous Integration, Continuous Deployment (CI/CD), and Infrastructure-as-Code (IaC) delivery platform for a fictional Bangalore auto-component manufacturer's **Vehicle Service Booking & History Tracker**.

Previously, developers deployed updates by manually copying files onto a live server—causing release downtime, environment drift, and risky manual rollbacks. This repository replaces that workflow with a containerised FastAPI and PostgreSQL web application, automated GitHub Actions CI/CD pipelines, Terraform-provisioned AWS ECS Fargate infrastructure, runtime secrets management, zero-downtime rolling updates with automatic circuit-breaker rollback, and CloudWatch observability.

---

## Architecture

![Auto Dealer CI/CD & AWS Cloud Deployment Architecture](docs/Architecture.png)

* **Source & CI/CD:** GitHub Actions (`.github/workflows/ci.yml` and `.github/workflows/cd.yml`) + GitHub Container Registry (`ghcr.io`).
* **Networking:** Custom AWS VPC (`10.0.0.0/16`) spanning two Availability Zones in **Asia Pacific (Sydney, `ap-southeast-2`)**, with strictly scoped public subnets for the Application Load Balancer and ECS Fargate tasks, and isolated private subnets for Amazon RDS PostgreSQL (zero public IP, no NAT Gateway needed).
* **Compute & Delivery:** Shared Application Load Balancer routing `:80` to Production (`autodealer-prod-svc`) and `:8080` to Staging (`autodealer-staging-svc`), backed by ECS Fargate rolling deployments with the Deployment Circuit Breaker enabled.
* **Security & Observability:** Database credentials dynamically generated and stored in AWS Secrets Manager (`autodealer-db-credentials`), injected into containers at runtime; Amazon CloudWatch dashboard (`autodealer-observability`), container logs (`/ecs/autodealer`), and SNS email alarms.

---

## Tech Stack

| Layer | Technologies |
|---|---|
| **Web Application** | Python 3.11, FastAPI (Web UI + REST API + `/health`), SQLAlchemy, Pydantic, Uvicorn |
| **Database** | PostgreSQL 16 (`postgres:16-alpine` locally via Docker Compose; Amazon RDS `db.t4g.micro` on AWS) |
| **Containerisation** | Docker (two-stage non-root `python:3.11-slim` build, ~170 MB) & Docker Compose |
| **CI Pipeline & Registry** | GitHub Actions (`ruff`, `pytest`, `aquasecurity/trivy-action@v0.36.0`, Docker Buildx) + GHCR |
| **CD & Release Safety** | GitHub Environments (Staging -> Manual Approval -> Production) + AWS ECS Circuit Breaker |
| **Infrastructure as Code** | Terraform (`hashicorp/aws ~> 5.75`, `hashicorp/random ~> 3.6`) |
| **Secrets Management** | AWS Secrets Manager (runtime injection) + GitHub Repository Secrets |
| **Monitoring & Alerting** | Amazon CloudWatch Dashboard, CloudWatch Metric Alarms, CloudWatch Logs, Amazon SNS |

---

## Verified Project Outcomes

* **Fast CI Execution:** Full CI pipeline (`lint-and-test`, `vulnerability-scan`, `build-and-push`) completed in **1m 16s** (50% Docker Buildx layer cache reuse, 6s image build).
* **Zero Known Vulnerabilities:** Trivy `v0.36.0` filesystem and container image scans confirmed **0 vulnerabilities** across Debian 13.8 OS packages and Python 3.11 dependencies.
* **Sub-15-Minute Zero-Downtime Delivery:** End-to-end promotion from `git push` through automated Staging (`3m 1s`), GitHub Environments manual approval, and Production rolling deployment completed in **under 10 minutes** with zero dropped requests.
* **Live Automatic Rollback Proof:** Deploying a deliberately broken task definition (`autodealer-task:7` with `SIMULATE_FAILURE=true`, returning HTTP `500` on `/health`) kept healthy revision `autodealer-task:6` online, triggered ALB health-check failure detection and connection draining, and automatically completed with status **`Rollback successful`** (`Deployment ID: IGxn8ZIHZU5iKn6zMGoGn`).
* **Live Observability:** CloudWatch dashboard verified API response latency between **`656 µs` and `7.1 ms`**, `49+` HTTP `2xx` responses with `0` `5xx` errors, steady ECS memory usage (~11.5%), and all 3 alarms in **`OK`** state with SNS actions enabled.
* **Reproducible & Cost-Free Lab Execution:** Entire AWS stack builds and tears down cleanly via Terraform (`apply` / `destroy`) at **$0 out of pocket** using AWS Free Plan credits.

---

## Repository Structure

```text
auto-dealer-cicd/
├── app/
│   ├── __init__.py
│   ├── database.py           # SQLAlchemy engine & Secrets Manager / env DB URL builder
│   ├── models.py             # ServiceBooking ORM model
│   └── main.py               # FastAPI Web UI, /bookings CRUD, and DB-aware /health probe
├── tests/
│   └── test_main.py          # Pytest unit tests (isolated SQLite test DB)
├── terraform/
│   ├── versions.tf           # Terraform & AWS/Random provider constraints
│   ├── variables.tf          # Parameterized region (ap-southeast-2), image URI, alert email
│   ├── network.tf            # VPC, IGW, 2 public + 2 private subnets, chained Security Groups
│   ├── secrets.tf            # Random DB password & AWS Secrets Manager secret
│   ├── database.tf           # Private DB subnet group & managed RDS PostgreSQL 16
│   ├── ecs.tf                # Shared ALB, target groups, IAM role, ECS cluster & services
│   ├── monitoring.tf         # CloudWatch dashboard, 3 metric alarms, SNS email topic
│   └── outputs.tf            # Production URL, Staging URL, and ECS cluster name
├── .github/
│   └── workflows/
│       ├── ci.yml            # Ruff lint, Pytest, Trivy FS & image scan, Buildx push to GHCR
│       └── cd.yml            # Automated Staging -> Manual Approval -> Production rollout
├── docs/
│   ├── architecture.png      # End-to-end CI/CD & AWS architecture diagram
│   ├── runbook.md            # Standard release, rollback, DR, and incident playbook
│   └── screenshots/          # Captured CI/CD, Trivy, ECS rollback, and CloudWatch evidence
├── Dockerfile                # Multi-stage non-root production build (~170 MB)
├── .dockerignore
├── docker-compose.yml        # Containerised FastAPI app + PostgreSQL 16 local stack
├── .env.example              # Environment variable template (zero real secrets)
├── requirements.txt          # Production Python dependencies
├── requirements-dev.txt      # Lint & test dependencies (ruff, pytest, httpx)
├── .gitignore
└── README.md
```

---

## Application Endpoints

| Method & Path | Description |
|---|---|
| `GET /` | Serves the Vehicle Service Booking & History Tracker web UI and active `APP_VERSION` |
| `GET /docs` | Interactive FastAPI Swagger / OpenAPI documentation |
| `GET /health` | Deep health probe verifying PostgreSQL connectivity (`SELECT 1`) and supporting `SIMULATE_FAILURE=true` for rollback testing |
| `POST /bookings` | Creates a new vehicle service booking (normalizes vehicle registration to uppercase) |
| `GET /bookings` | Lists service history records, with optional `?vehicle_reg=KA01AB1234` filtering |

---

## Local Development Quick Start

No local PostgreSQL installation is required—both the web application and PostgreSQL 16 run in Docker containers.

### 1. Run with Docker Compose
```powershell
git clone [https://github.com/AbhishekYawalkar21/auto-dealer-cicd.git](https://github.com/AbhishekYawalkar21/auto-dealer-cicd.git)
cd auto-dealer-cicd

# Create your local .env file from the template and set a local DB_PASSWORD
Copy-Item .env.example .env

# Build the multi-stage image and start the app + PostgreSQL
docker compose up --build -d
```

Open the application in your browser:
* **Web UI:** `http://localhost:8000`
* **API Docs:** `http://localhost:8000/docs`
* **Health Check:** `http://localhost:8000/health`

Stop and remove local containers and volumes when finished:
```powershell
docker compose down -v
```

### 2. Run Linting and Unit Tests Locally
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1        # macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
ruff check app tests
pytest -v
```

---

## Cloud Infrastructure Provisioning (Terraform)

### Prerequisites
* AWS CLI configured (`aws configure`) with region `ap-southeast-2`
* Terraform `>= 1.6.0` installed

### Provision AWS Infrastructure
Create a gitignored `terraform/terraform.tfvars` file:
```hcl
aws_region      = "ap-southeast-2"
container_image = "ghcr.io/abhishekyawalkar21/auto-dealer-cicd:latest"
alert_email     = "your-email@example.com"
```

Initialize and apply:
```powershell
cd terraform
terraform init
terraform fmt -check
terraform validate
terraform apply -auto-approve
```

Confirm the SNS subscription email sent to `alert_email`, then verify both endpoints returned by Terraform outputs:
```powershell
$prodUrl = terraform output -raw production_url
$stgUrl  = terraform output -raw staging_url
curl.exe "$stgUrl/health"
curl.exe "$prodUrl/health"
```

### Clean Teardown (Cost Control & Disaster Recovery Proof)
```powershell
cd terraform
terraform destroy -auto-approve
```

---

## CI/CD Pipeline & GitHub Configuration

### Required GitHub Repository Secrets (`Settings -> Secrets and variables -> Actions`)
* `AWS_ACCESS_KEY_ID` — IAM deployer Access Key ID
* `AWS_SECRET_ACCESS_KEY` — IAM deployer Secret Access Key
* `AWS_REGION` — `ap-southeast-2`

### Required GitHub Environments (`Settings -> Environments`)
* **`staging`** — Automatic deployment immediately after CI succeeds on `main`
* **`production`** — Protected with **Required reviewers** enabled for manual approval before Production rollout

### Workflow Summary
1. **CI (`.github/workflows/ci.yml`):** Runs on every push/PR to `main` -> Ruff linting -> Pytest unit tests -> Trivy `v0.36.0` filesystem/IaC scan -> Multi-stage Docker Buildx push to `ghcr.io/abhishekyawalkar21/auto-dealer-cicd:<git-sha>` and `:latest` -> Trivy `v0.36.0` container image scan.
2. **CD (`.github/workflows/cd.yml`):** Triggers on successful CI completion on `main` -> Renders immutable ECS task definition with exact commit SHA image -> Deploys to `autodealer-staging-svc` -> Pauses for manual approval -> Rolls out to `autodealer-prod-svc`.

---

## Zero-Downtime & Rollback Strategy

1. **Shift-Left Quality & Security Gates:** Ruff, Pytest, Trivy `v0.36.0` (`exit-code: 1` on fixable `CRITICAL` CVEs), and Staging verification block broken builds before Production.
2. **Rolling Capacity Buffer:** ECS services enforce `deployment_minimum_healthy_percent = 100` and `deployment_maximum_percent = 200`, ensuring existing healthy tasks remain live while replacement tasks boot and stabilize.
3. **Database-Aware Health Probing:** The ALB probes `GET /health` every 15 seconds. Traffic shifts only after two consecutive HTTP `200` responses verifying both the FastAPI app and live RDS PostgreSQL connectivity (`SELECT 1`).
4. **Automatic Circuit Breaker & Manual Fallback:** Both services enable `deployment_circuit_breaker { enable = true; rollback = true }`. Any failed release is drained and reverted automatically to the previous healthy task revision with zero downtime. For business-logic regressions that pass `/health`, operators can roll back manually in seconds—see [`docs/runbook.md`](docs/runbook.md) for the exact AWS CLI command.

---

## Secrets Management

* **Zero Secrets in Git:** `.env` and `terraform/*.tfvars` are strictly excluded in `.gitignore`. `docker-compose.yml` uses `${DB_PASSWORD:?Set DB_PASSWORD in .env}` so no fallback passwords exist in code.
* **Runtime Secret Injection:** Terraform generates a 20-character random RDS password and stores the JSON credential payload in **AWS Secrets Manager** (`autodealer-db-credentials`). The ECS task execution IAM role reads and injects `DB_USER`, `DB_PASSWORD`, `DB_NAME`, `DB_HOST`, and `DB_PORT` into container memory at startup.

---

## Monitoring & Alerting (CloudWatch)

| Signal | Metric & Namespace | Alarm Name & Threshold |
|---|---|---|
| **API Latency** | `AWS/ApplicationELB` — `TargetResponseTime` (Avg) | `autodealer-alb-high-latency`: `> 1.0s` for 2 datapoints in 2 min -> SNS Email |
| **HTTP 5xx Errors** | `AWS/ApplicationELB` — `HTTPCode_Target_5XX_Count` (Sum) | `autodealer-alb-5xx-errors`: `> 5` errors for 1 datapoint in 1 min -> SNS Email |
| **ECS Resource Usage** | `AWS/ECS` — `CPUUtilization` & `MemoryUtilization` | `autodealer-ecs-high-cpu`: CPU `> 80%` for 2 datapoints in 2 min -> SNS Email |
| **Container Logs** | CloudWatch Logs (`/ecs/autodealer`) | 3-day retention within CloudWatch Always Free tier |

---

## Estimated Monthly AWS Cost (`ap-southeast-2` Sydney)

Estimated 24/7 production operating cost (730 hours/month) versus actual project lab cost:

| Service | 24/7 Production Sizing | Est. Monthly (USD) | Lab Cost |
|---|---|---:|---:|
| **ECS Fargate (Prod + Staging)** | 2 tasks × (0.25 vCPU, 0.5 GB RAM) | $20.73 | $0.00 (Free credits) |
| **Application Load Balancer** | 1 shared ALB (`:80` & `:8080`, low LCU) | $20.00 | $0.00 (Free credits) |
| **Amazon RDS PostgreSQL 16** | `db.t4g.micro`, Single-AZ, 20 GB `gp2` | $21.00 | $0.00 (Free credits) |
| **Public IPv4 Addresses** | 4 IPs (ALB ENIs + 2 ECS tasks) | $14.60 | $0.00 (Free credits) |
| **AWS Secrets Manager** | 1 JSON database credentials secret | $0.40 | $0.00 (Free credits) |
| **Amazon CloudWatch & SNS** | 1 dashboard, 3 alarms, <5 GB logs | $0.00 | $0.00 (Always Free) |
| **GitHub Actions & GHCR** | Public repository | $0.00 | $0.00 (Always Free) |
| **Total Estimated Cost** | *NAT Gateway avoided (saves ~$43/mo)* | **~$76.73 / month** | **$0.00 out of pocket** |

---

## Documentation & Operations

* **Operational Runbook:** [`docs/runbook.md`](docs/runbook.md) — Standard release workflow, rollback commands, Terraform disaster recovery, and CloudWatch incident response.
* **Architecture Diagram:** [`docs/architecture.png`](docs/Architecture.png)
* **Verification Screenshots:** [`docs/screenshots/`](docs/screenshots/) — GitHub Actions CI/CD runs, Trivy security scan output, ECS Circuit Breaker rollback proof, CloudWatch dashboard, and CloudWatch alarms.

---

## Author

**Abhishek Yawalkar** — [GitHub](https://github.com/AbhishekYawalkar21)