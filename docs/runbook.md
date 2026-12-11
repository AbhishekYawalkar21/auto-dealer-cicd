# Auto Dealer CI/CD — Operational Runbook

This runbook documents standard release execution, zero-downtime deployment verification, automatic and manual rollback procedures, disaster recovery via Terraform, secrets rotation, and CloudWatch incident response for the **Auto Dealer Vehicle Service Booking & History Tracker** running in **AWS Asia Pacific (Sydney, `ap-southeast-2`)**.

---

## 1. Environment & Resource Reference

| Component | Identifier / Endpoint |
|---|---|
| **GitHub Repository** | `https://github.com/AbhishekYawalkar21/auto-dealer-cicd` |
| **Container Registry** | `ghcr.io/abhishekyawalkar21/auto-dealer-cicd` |
| **AWS Region** | `ap-southeast-2` (Asia Pacific — Sydney) |
| **ECS Cluster** | `autodealer-cluster` |
| **ECS Services** | `autodealer-staging-svc` (ALB `:8080`) / `autodealer-prod-svc` (ALB `:80`) |
| **ECS Task Definition Family** | `autodealer-task` |
| **Managed Database** | Amazon RDS PostgreSQL 16 (`autodealer-pg`, private subnets, port `5432`) |
| **Secrets Manager Secret** | `autodealer-db-credentials` |
| **CloudWatch Log Group** | `/ecs/autodealer` (3-day retention) |
| **CloudWatch Dashboard** | `autodealer-observability` |

---

## 2. Standard Release Procedure

1. **Create a Feature Branch & Pull Request**
   * Develop and test locally using `docker compose up --build -d`, `ruff check app tests`, and `pytest -v`.
   * Open a Pull Request targeting `main`. Confirm the GitHub Actions CI checks (`lint-and-test` and `vulnerability-scan`) pass cleanly.
2. **Merge to `main` (CI Build & Security Gate)**
   * Merging triggers `.github/workflows/ci.yml`: Ruff linting, Pytest unit tests, Trivy `v0.36.0` filesystem scan, multi-stage Docker Buildx push (`:<git-sha>` and `:latest`) to GHCR, and Trivy `v0.36.0` container image scan.
   * Confirm the Trivy scan exits with `0` fixable `CRITICAL` vulnerabilities.
3. **Automated Staging Deployment & Verification**
   * Upon CI success, `.github/workflows/cd.yml` automatically registers a new immutable ECS task definition revision pointing to the exact `<git-sha>` image and deploys it to `autodealer-staging-svc`.
   * Verify Staging endpoints before approving Production:
     ```powershell
     $stgUrl = terraform -chdir=terraform output -raw staging_url
     curl.exe "$stgUrl/health"
     curl.exe "$stgUrl/bookings"
     ```
4. **Manual Approval & Production Rollout**
   * In GitHub **Actions**, open the waiting **CD - Deploy Staging to Production** run.
   * Click **Review deployments**, select `production`, and click **Approve and deploy**.
   * Monitor `deploy-production` until ECS service stability completes (typical total CI + CD lead time: under 10 minutes).
   * Confirm Production health and version:
     ```powershell
     $prodUrl = terraform -chdir=terraform output -raw production_url
     curl.exe "$prodUrl/health"
     ```

---

## 3. Rollback Strategy & Procedures

### 3.1 Automatic Rollback (Primary Safeguard)
Both `autodealer-staging-svc` and `autodealer-prod-svc` are configured in `terraform/ecs.tf` with:
* `deployment_minimum_healthy_percent = 100` and `deployment_maximum_percent = 200` (existing healthy tasks stay online while replacement tasks start).
* Application Load Balancer health checks probing `GET /health` every 15 seconds (requiring 2 consecutive HTTP `200` responses verifying both FastAPI and live RDS PostgreSQL connectivity via `SELECT 1`).
* `deployment_circuit_breaker { enable = true; rollback = true }`.

If a broken release crashes at startup or returns non-200 responses on `/health` (verified live using `SIMULATE_FAILURE=true` on `autodealer-task:7`, Deployment ID `IGxn8ZIHZU5iKn6zMGoGn`), ECS automatically stops the unhealthy task, drains connections, and completes rollback to the previous healthy revision (`Rollback successful`) with zero customer downtime.

### 3.2 Manual Emergency Rollback (If a Logic Bug Passes `/health`)
If a functional defect passes HTTP `200` health checks after release, roll back Production to the previous stable task definition revision immediately:

1. **List recent task definition revisions:**
   ```powershell
   aws ecs list-task-definitions `
     --region ap-southeast-2 `
     --family-prefix autodealer-task `
     --sort DESC `
     --max-items 5
   ```
2. **Revert the Production ECS service to the prior stable revision:**
   ```powershell
   aws ecs update-service `
     --region ap-southeast-2 `
     --cluster autodealer-cluster `
     --service autodealer-prod-svc `
     --task-definition autodealer-task:<PREVIOUS_STABLE_REVISION>
   ```
3. **Wait for stability and verify:**
   ```powershell
   aws ecs wait services-stable `
     --region ap-southeast-2 `
     --cluster autodealer-cluster `
     --services autodealer-prod-svc
   ```
4. **Deregister any faulty manual test revisions** (e.g., revisions containing `SIMULATE_FAILURE=true`) so future CD runs never inherit bad environment variables:
   ```powershell
   aws ecs deregister-task-definition `
     --region ap-southeast-2 `
     --task-definition autodealer-task:<FAULTY_REVISION>
   ```

---

## 4. Disaster Recovery & Environment Teardown (Terraform)

### 4.1 Full Infrastructure Rebuild from Code
Ensure `terraform/terraform.tfvars` (gitignored) contains:
```hcl
aws_region      = "ap-southeast-2"
container_image = "ghcr.io/abhishekyawalkar21/auto-dealer-cicd:latest"
alert_email     = "<ALERT_EMAIL>"
```
Run from the repository root:
```powershell
cd terraform
terraform init
terraform validate
terraform apply -auto-approve
```
Confirm the Amazon SNS subscription confirmation email sent to `alert_email` so CloudWatch alerts deliver to your inbox.

### 4.2 Clean Infrastructure Teardown (Lab Cost Control)
```powershell
cd terraform
terraform destroy -auto-approve
```

---

## 5. Secrets Management & Rotation

* **No Secrets in Git:** `.env` and `terraform/*.tfvars` are ignored by `.gitignore`. Never commit credentials or access keys.
* **Database Credentials (`autodealer-db-credentials`):** Managed by AWS Secrets Manager and injected at container startup via the ECS task execution IAM role. To rotate:
  1. Update the password in RDS and AWS Secrets Manager (or taint `random_password.db_password` and apply via Terraform during a maintenance window).
  2. Force a rolling redeployment so ECS tasks load the new secret version:
     ```powershell
     aws ecs update-service --region ap-southeast-2 --cluster autodealer-cluster --service autodealer-prod-svc --force-new-deployment
     aws ecs update-service --region ap-southeast-2 --cluster autodealer-cluster --service autodealer-staging-svc --force-new-deployment
     ```
* **CI/CD Deployer Keys:** Rotate `terraform-deployer` IAM access keys periodically in AWS IAM and update `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY` under **GitHub → Settings → Secrets and variables → Actions**.

---

## 6. CloudWatch Incident Response Playbook

| CloudWatch Alarm | Metric & Threshold | First-Line Triage | Remediation Action |
|---|---|---|---|
| `autodealer-alb-5xx-errors` | `HTTPCode_Target_5XX_Count > 5` (1 datapoint in 1 min) | Inspect `/ecs/autodealer` logs in CloudWatch for Python tracebacks, DB connection failures, or Secrets Manager errors. | If correlated with a recent deployment, execute Section 3.2 Manual Rollback. Check RDS status and security group rules on port `5432`. |
| `autodealer-alb-high-latency` | `TargetResponseTime > 1.0s` (2 datapoints in 2 min) | Compare ALB latency against RDS `CPUUtilization`, `DatabaseConnections`, and ECS `MemoryUtilization` on `autodealer-observability`. | Optimize slow SQL queries/indexes, tune SQLAlchemy pool settings, or scale RDS instance class in `terraform/database.tf`. |
| `autodealer-ecs-high-cpu` | `CPUUtilization > 80%` (2 datapoints in 2 min) | Review ALB `RequestCount` for traffic spikes and `/ecs/autodealer` logs for runaway request loops. | Increase `desired_count` (or task CPU/memory) in `terraform/ecs.tf`, apply via Terraform, or add ECS Target Tracking Auto Scaling. |

### Quick CLI Diagnostic Commands (`ap-southeast-2`)
```powershell
# Check ECS service status, desired vs running count, and active deployments
aws ecs describe-services `
  --region ap-southeast-2 `
  --cluster autodealer-cluster `
  --services autodealer-prod-svc autodealer-staging-svc `
  --query "services[*].{Service:serviceName,Status:status,Running:runningCount,Desired:desiredCount,TaskDef:taskDefinition}" `
  --output table

# Tail recent container logs from CloudWatch
aws logs tail /ecs/autodealer --region ap-southeast-2 --since 15m

# Check current state of all CloudWatch alarms
aws cloudwatch describe-alarms `
  --region ap-southeast-2 `
  --alarm-name-prefix autodealer- `
  --query "MetricAlarms[*].{Alarm:AlarmName,State:StateValue,Reason:StateReason}" `
  --output table
```