#!/usr/bin/env bash
set -euo pipefail

# Required env vars
: "${AWS_REGION:?AWS_REGION is required}"
: "${AWS_ACCOUNT_ID:?AWS_ACCOUNT_ID is required}"
: "${ECR_REPO:?ECR_REPO is required}"
: "${IMAGE_TAG:?IMAGE_TAG is required}"

CLUSTER=${CLUSTER:-pizza-cluster}
SERVICE=${SERVICE:-pizza-service}

IMAGE_URI="${AWS_ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com/${ECR_REPO}:${IMAGE_TAG}"

echo "Logging into ECR..."
aws ecr get-login-password --region "$AWS_REGION" | docker login --username AWS --password-stdin "${AWS_ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com"

echo "Building image ${IMAGE_URI}..."
docker build -t "${ECR_REPO}:${IMAGE_TAG}" .

echo "Tagging image..."
docker tag "${ECR_REPO}:${IMAGE_TAG}" "${IMAGE_URI}"

echo "Pushing image to ECR..."
docker push "${IMAGE_URI}"

cat <<EOF

# To deploy the new image to ECS (example; adjust task definition as needed):
# aws ecs update-service \
#   --cluster ${CLUSTER} \
#   --service ${SERVICE} \
#   --force-new-deployment \
#   --region ${AWS_REGION}

EOF

