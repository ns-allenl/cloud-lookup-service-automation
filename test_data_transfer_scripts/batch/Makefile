# Load environment variables from dev.env file if it exists
-include .env

VERSION := latest

# Use the loaded variables
AWS_REGION := us-east-1
AWS_ECR_URL ?=                             # Should be in dev.env
AWS_ECR_REPO ?=                            # Should be in dev.env

SERVICE_IMAGE_NAME ?= nsiq-url-masterdb-merger
DOCKER_FILE ?= Dockerfile
CONTAINER_NAME ?= ${SERVICE_IMAGE_NAME}
SUBMIT_JOB_CONFIG_FILE ?= ./merger-pipeline-testing/config.predev.p.json
INTERVAL_HOURS ?= 24

##@ Helpers


.PHONY: help

help: ## Display this help.
	@awk 'BEGIN {FS = ":.*##"; printf "\nUsage:\n  make \033[36m\033[0m\n"} /^[a-zA-Z_-]+:.*?##/ { printf "  \033[36m%-15s\033[0m %s\n", $$1, $$2 } /^##@/ { printf "\n\033[1m%s\033[0m\n", substr($$0, 5) } ' $(MAKEFILE_LIST) && echo

printenv: ## Print the environment variables
	@echo "VERSION: $(VERSION)"
	@echo "SERVICE_IMAGE_NAME: $(SERVICE_IMAGE_NAME)"


##@ Operations


build: ## Build the docker image (make sure you turn on the netskope client VPN)
	@echo "Building the service image"
	@docker build --pull . -f $(DOCKER_FILE) --no-cache \
		--platform linux/amd64 -t $(SERVICE_IMAGE_NAME)

run: stop ## Run the docker image
	@echo "Running the service image"
	@docker run -d --name $(CONTAINER_NAME) \
		--platform linux/amd64 \
		--network host \
		-e AWS_ACCESS_KEY_ID="$(AWS_ACCESS_KEY_ID)" \
		-e AWS_ACCESS_KEY_ID="$(AWS_SECRET_ACCESS_KEY)" \
		-e AWS_SESSION_TOKEN="$(AWS_SESSION_TOKEN)" \
		$(SERVICE_IMAGE_NAME):latest

push: build ## Push the docker image to ECR
	@echo "Pushing the service image to ECR: $(AWS_ECR_URL)/$(AWS_ECR_REPO)"
	@aws ecr get-login-password --region $(AWS_REGION) | \
		docker login --username AWS --password-stdin $(AWS_ECR_URL)
	@docker tag $(SERVICE_IMAGE_NAME) $(AWS_ECR_URL)/$(AWS_ECR_REPO):latest
	@docker tag $(SERVICE_IMAGE_NAME) $(AWS_ECR_URL)/$(AWS_ECR_REPO):$(VERSION)
	@docker push $(AWS_ECR_URL)/$(AWS_ECR_REPO):latest
	@docker push $(AWS_ECR_URL)/$(AWS_ECR_REPO):$(VERSION)

local-run-merger-pipeline: ## Run the local merger pipeline script
	@echo "Running the local merger pipeline script"
	@echo "Using environment variables for configuration"
	@python3 ./merger-pipeline-testing/local-run-merger-pipeline.py
	@echo "Job submitted to AWS Batch"



stop: ## Stop the docker container
	@echo "Clean up any previous containers"
	@docker ps -a | grep $(CONTAINER_NAME) && \
		docker stop $(CONTAINER_NAME) && \
		docker rm $(CONTAINER_NAME) || true
