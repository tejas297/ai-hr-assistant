#!/usr/bin/env bash
# One-time AWS setup for the AI HR Assistant backend.
# Creates: GitHub OIDC provider, shared GitHub deploy role (OIDC),
# ECR repository, ECS execution + infrastructure roles.
# Idempotent: safe to re-run; existing resources are reused.
#
# Usage:
#   ./infra/bootstrap.sh
# Override defaults with env vars, e.g.:
#   AWS_REGION=ap-south-1 GITHUB_ORG=tejas297 ./infra/bootstrap.sh
set -euo pipefail

AWS_REGION="${AWS_REGION:-ap-south-1}"
GITHUB_ORG="${GITHUB_ORG:-tejas297}"
BACKEND_REPO="${BACKEND_REPO:-ai-hr-assistant}"
FRONTEND_REPO="${FRONTEND_REPO:-hr-assistant-frontend}"
ECR_REPOSITORY="${ECR_REPOSITORY:-ai-hr-assistant-backend}"
DEPLOY_ROLE_NAME="${DEPLOY_ROLE_NAME:-github-ai-hr-assistant-deploy}"
EXECUTION_ROLE_NAME="${EXECUTION_ROLE_NAME:-ai-hr-assistant-ecs-execution}"
INFRA_ROLE_NAME="${INFRA_ROLE_NAME:-ai-hr-assistant-ecs-infra}"

echo "==> Checking AWS login..."
ACCOUNT_ID="$(aws sts get-caller-identity --query Account --output text)"
echo "    Account: ${ACCOUNT_ID}, Region: ${AWS_REGION}"

echo "==> Ensuring GitHub OIDC provider..."
PROVIDER_ARN="$(aws iam list-open-id-connect-providers \
  --query "OpenIDConnectProviderList[?contains(Arn, 'token.actions.githubusercontent.com')].Arn | [0]" \
  --output text)"
if [ -z "${PROVIDER_ARN}" ] || [ "${PROVIDER_ARN}" = "None" ]; then
  PROVIDER_ARN="$(aws iam create-open-id-connect-provider \
    --url https://token.actions.githubusercontent.com \
    --client-id-list sts.amazonaws.com \
    --thumbprint-list 6938fd4d98bab03faadb97b34396831e3780aea1 \
    --query OpenIDConnectProviderArn --output text)"
  echo "    Created: ${PROVIDER_ARN}"
else
  echo "    Reusing: ${PROVIDER_ARN}"
fi

echo "==> Ensuring ECR repository '${ECR_REPOSITORY}'..."
if aws ecr describe-repositories --repository-names "${ECR_REPOSITORY}" \
    --region "${AWS_REGION}" >/dev/null 2>&1; then
  echo "    Already exists."
else
  aws ecr create-repository --repository-name "${ECR_REPOSITORY}" \
    --region "${AWS_REGION}" --image-scanning-configuration scanOnPush=true >/dev/null
  echo "    Created."
fi

echo "==> Ensuring deploy role '${DEPLOY_ROLE_NAME}' (trusted by both repos in classic and ID token formats)..."
TRUST_JSON="$(mktemp)"
cat > "${TRUST_JSON}" <<EOF
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {"Federated": "${PROVIDER_ARN}"},
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {"token.actions.githubusercontent.com:aud": "sts.amazonaws.com"},
        "StringLike": {
          "token.actions.githubusercontent.com:sub": [
            "repo:${GITHUB_ORG}/${BACKEND_REPO}:*",
            "repo:${GITHUB_ORG}@*/${BACKEND_REPO}@*:*",
            "repo:${GITHUB_ORG}/${FRONTEND_REPO}:*",
            "repo:${GITHUB_ORG}@*/${FRONTEND_REPO}@*:*"
          ]
        }
      }
    }
  ]
}
EOF
if aws iam get-role --role-name "${DEPLOY_ROLE_NAME}" >/dev/null 2>&1; then
  aws iam update-assume-role-policy --role-name "${DEPLOY_ROLE_NAME}" \
    --policy-document "file://${TRUST_JSON}"
  echo "    Role exists, trust policy updated."
else
  aws iam create-role --role-name "${DEPLOY_ROLE_NAME}" \
    --assume-role-policy-document "file://${TRUST_JSON}" \
    --description "GitHub Actions OIDC deploy role for AI HR Assistant" >/dev/null
  echo "    Created."
fi

echo "==> Attaching backend deploy permissions to '${DEPLOY_ROLE_NAME}'..."
POLICY_JSON="$(mktemp)"
cat > "${POLICY_JSON}" <<EOF
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "EcrPush",
      "Effect": "Allow",
      "Action": [
        "ecr:BatchCheckLayerAvailability",
        "ecr:BatchGetImage",
        "ecr:CompleteLayerUpload",
        "ecr:DescribeImages",
        "ecr:DescribeRepositories",
        "ecr:GetDownloadUrlForLayer",
        "ecr:InitiateLayerUpload",
        "ecr:PutImage",
        "ecr:UploadLayerPart"
      ],
      "Resource": "arn:aws:ecr:${AWS_REGION}:${ACCOUNT_ID}:repository/${ECR_REPOSITORY}"
    },
    {
      "Sid": "EcrAuth",
      "Effect": "Allow",
      "Action": "ecr:GetAuthorizationToken",
      "Resource": "*"
    },
    {
      "Sid": "EcsExpressDeploy",
      "Effect": "Allow",
      "Action": [
        "ecs:*",
        "ec2:*",
        "elasticloadbalancing:*",
        "logs:*",
        "servicediscovery:*",
        "cloudformation:*",
        "route53:*"
      ],
      "Resource": "*"
    },
    {
      "Sid": "PassEcsRoles",
      "Effect": "Allow",
      "Action": "iam:PassRole",
      "Resource": [
        "arn:aws:iam::${ACCOUNT_ID}:role/${EXECUTION_ROLE_NAME}",
        "arn:aws:iam::${ACCOUNT_ID}:role/${INFRA_ROLE_NAME}"
      ]
    }
  ]
}
EOF
aws iam put-role-policy --role-name "${DEPLOY_ROLE_NAME}" \
  --policy-name backend-deploy --policy-document "file://${POLICY_JSON}"
echo "    Attached inline policy 'backend-deploy'."
echo "    (Frontend S3/CloudFront permissions are added by the frontend bootstrap.)"

echo "==> Ensuring ECS execution role '${EXECUTION_ROLE_NAME}'..."
ECS_TRUST="$(mktemp)"
cat > "${ECS_TRUST}" <<EOF
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {"Service": "ecs-tasks.amazonaws.com"},
      "Action": "sts:AssumeRole"
    }
  ]
}
EOF
if aws iam get-role --role-name "${EXECUTION_ROLE_NAME}" >/dev/null 2>&1; then
  echo "    Already exists."
else
  aws iam create-role --role-name "${EXECUTION_ROLE_NAME}" \
    --assume-role-policy-document "file://${ECS_TRUST}" \
    --description "ECS task execution role for AI HR Assistant" >/dev/null
  echo "    Created."
fi
aws iam attach-role-policy --role-name "${EXECUTION_ROLE_NAME}" \
  --policy-arn arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy
echo "    Attached AmazonECSTaskExecutionRolePolicy."

echo "==> Ensuring ECS infrastructure role '${INFRA_ROLE_NAME}'..."
INFRA_TRUST="$(mktemp)"
cat > "${INFRA_TRUST}" <<EOF
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {"Service": "ecs.amazonaws.com"},
      "Action": "sts:AssumeRole"
    }
  ]
}
EOF
if aws iam get-role --role-name "${INFRA_ROLE_NAME}" >/dev/null 2>&1; then
  echo "    Already exists."
else
  aws iam create-role --role-name "${INFRA_ROLE_NAME}" \
    --assume-role-policy-document "file://${INFRA_TRUST}" \
    --description "ECS infrastructure role for AI HR Assistant Express deploy" >/dev/null
  echo "    Created."
fi
INFRA_POLICY="$(mktemp)"
cat > "${INFRA_POLICY}" <<EOF
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "ecs:*",
        "ec2:*",
        "elasticloadbalancing:*",
        "logs:*",
        "servicediscovery:*",
        "cloudformation:*",
        "route53:*"
      ],
      "Resource": "*"
    }
  ]
}
EOF
aws iam put-role-policy --role-name "${INFRA_ROLE_NAME}" \
  --policy-name ecs-infra --policy-document "file://${INFRA_POLICY}"
echo "    Attached inline policy 'ecs-infra'."
aws iam attach-role-policy --role-name "${INFRA_ROLE_NAME}" \
  --policy-arn arn:aws:iam::aws:policy/service-role/AmazonECSInfrastructureRoleforExpressGatewayServices
echo "    Attached AmazonECSInfrastructureRoleforExpressGatewayServices."

echo "==> Ensuring ECS service-linked role..."
if aws iam get-role --role-name AWSServiceRoleForECS >/dev/null 2>&1; then
  echo "    Already exists."
else
  aws iam create-service-linked-role --aws-service-name ecs.amazonaws.com >/dev/null
  echo "    Created."
fi

rm -f "${TRUST_JSON}" "${POLICY_JSON}" "${ECS_TRUST}" "${INFRA_TRUST}" "${INFRA_POLICY}"

DEPLOY_ROLE_ARN="arn:aws:iam::${ACCOUNT_ID}:role/${DEPLOY_ROLE_NAME}"
EXECUTION_ROLE_ARN="arn:aws:iam::${ACCOUNT_ID}:role/${EXECUTION_ROLE_NAME}"
INFRA_ROLE_ARN="arn:aws:iam::${ACCOUNT_ID}:role/${INFRA_ROLE_NAME}"

cat <<EOF

Done. Next steps (see DEPLOY.md for details):

1. Create Postgres with pgvector (easiest: Neon or Supabase; or RDS PostgreSQL 16),
   run: CREATE EXTENSION vector;
   then create tables:  DATABASE_URL='<url>' python scripts/init_db.py

2. In GitHub repo ${GITHUB_ORG}/${BACKEND_REPO} -> Settings -> Environments -> dev,
   add these SECRETS:
     AWS_DEPLOY_ROLE_ARN        = ${DEPLOY_ROLE_ARN}
     ECS_EXECUTION_ROLE_ARN     = ${EXECUTION_ROLE_ARN}
     ECS_INFRASTRUCTURE_ROLE_ARN= ${INFRA_ROLE_ARN}
     DATABASE_URL               = <your postgres URL>
     GROQ_API_KEY               = <your groq key>
     JWT_SECRET_KEY             = <long random string, e.g. openssl rand -hex 32>
     ADMIN_USERNAME             = <admin username>
     ADMIN_PASSWORD             = <admin password>
     CORS_ORIGINS               = https://<your-cloudfront-domain>
   (all values above go under the environment's Secrets tab)

3. Push to main. The test job runs first; deploy runs only if tests pass.
EOF
