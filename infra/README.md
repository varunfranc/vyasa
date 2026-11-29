# Infra runbook

Terraform for one environment per state file: `staging` and `prod`, both in **ap-south-1 (Mumbai)**.

## What it creates
VPC (2 AZs, private subnets, NAT, S3 gateway endpoint) · RDS Postgres 17 (encrypted, forced TLS, 7-day backups, multi-AZ in prod) · S3 media bucket (private, lifecycle: `tmp/` 1 day, `notes/` 30 days, `blessings/` 1 year) · ECR · Secrets Manager (one JSON secret) · ECS Fargate cluster with `api`, `worker` and `agent` services plus a `migrate` task · ALB (TLS 1.3, `/internal/*` blocked at the edge) · WAF (per-IP rate limit, AWS common rules) · agent autoscaling (CPU, plus a 5:15–9:30 IST morning pre-warm) · CloudWatch alarms → SNS · GitHub OIDC deploy role.

## First-time setup (per environment)
1. Create an S3 bucket for Terraform state (once per account).
2. Request an ACM certificate in ap-south-1 for the API domain and put its ARN and the domain in `environments/<env>.tfvars`.
3. Apply:
   ```sh
   cd infra/terraform
   terraform init -backend-config="bucket=<state-bucket>" -backend-config="key=vyasa/staging.tfstate"
   terraform apply -var-file=environments/staging.tfvars
   ```
   Set `create_github_oidc_provider = true` in only one environment per AWS account.
4. Fill the provider keys in the app secret (Terraform wrote the DB URL and an internal token; it ignores later edits):
   ```sh
   aws secretsmanager get-secret-value --secret-id vyasa-staging/app --query SecretString --output text > s.json
   # edit s.json: ANTHROPIC_API_KEY, SARVAM_API_KEY, LIVEKIT_*, VYASA_WA_*, VYASA_FCM_*, ...
   aws secretsmanager put-secret-value --secret-id vyasa-staging/app --secret-string file://s.json && rm s.json
   ```
5. In GitHub, create the environment `staging` (and `prod`, with required reviewers) with the variable `AWS_DEPLOY_ROLE_ARN` = `terraform output deploy_role_arn`.
6. Run the **backend-deploy** workflow. It builds the image, runs migrations as a one-off task, then rolls the services. Until the first deploy, the services have no image to start.
7. Point DNS for the domain at `terraform output alb_dns_name`. Subscribe on-call to `alerts_topic_arn`.

## Third-party setup
- **LiveKit Cloud:** a project in the India region. For phone calls, create an outbound SIP trunk to an Indian provider (Exotel, Plivo or Vobiz) with a DLT-registered caller ID, and put its id in `VYASA_LIVEKIT_SIP_TRUNK_ID`.
- **WhatsApp Cloud API:** webhook URL `https://<domain>/v1/webhooks/whatsapp` with verify token `VYASA_WA_VERIFY_TOKEN`; subscribe to `messages`. Register these templates (language `hi`, category Utility) and wait for approval:

  | Name | Body | Button |
  |---|---|---|
  | `vyasji_sandesh` | Namaste {{1}}. Vyas ji ka ek chhota sa sandesh aaya hai. | Quick reply: Suniye |
  | `vyasji_gift_intro` | Namaste {{1}}. Aapke {{2}} ne aapke liye Vyas ji ko bheja hai. Roz subah paanch minute ki pyaari si baatcheet. | Quick reply: Suniye |
  | `vyasji_gift_first_call` | {{1}} ji, {{2}} ne aaj Vyas ji se pehli baar baat ki. Unki baatein sirf unki rahengi. 🙏 | none |
- **FCM:** a Firebase project; a service account with the Firebase Messaging role, as JSON in `VYASA_FCM_SERVICE_ACCOUNT_JSON`.
- **Ops alerts:** a Slack incoming webhook in `VYASA_OPS_ALERT_WEBHOOK_URL` (safety flags from calls).

## Cost notes (staging, rough)
Fargate (4 small tasks) plus a t4g.small RDS instance plus one NAT gateway is the bulk of the fixed cost. Per-call cost is dominated by Sarvam, Claude and LiveKit minutes, not AWS.
