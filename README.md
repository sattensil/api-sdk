# AI CI/CD Demo with LaunchDarkly

A complete CI/CD system for deploying AI model configurations with progressive rollout, automated metrics monitoring, and approval workflows.

[Read the full technical writeup in BLOG.md](BLOG.md)

## Overview

This project demonstrates a production-ready approach to deploying AI model changes using:

- **YAML-driven Configuration**: Version-controlled AI config definitions in Git
- **Progressive Rollout**: Automated progressive rollout (5% → 25% → 50% → 100%) with metrics-based decisions
- **Metrics Monitoring**: LaunchDarkly AI SDK automatically tracks metrics (completions, errors, latency)
- **Auto-Progress/Rollback**: Metrics-based thresholds for automatic advancement or rollback
- **Approval Workflows**: GitHub Actions environment protection for production deployments
- **GitHub Actions CI/CD**: Automated validation, deployment, and rollout orchestration
- **Demo Application**: Flask chatbot that generates real metrics for validation

## Architecture

```
┌─────────────┐
│   Git Repo  │  ← Version-controlled AI configs (manifest.yaml)
└──────┬──────┘
       │
       ├─────────────┐
       │             │
   ┌───▼────┐   ┌───▼──────────┐
   │  Test  │   │  Production  │
   │  Env   │   │     Env      │
   └───┬────┘   └───┬──────────┘
       │            │
       │        ┌───▼─────────┐
       │        │  Approval   │ ← GitHub Actions approval
       │        └───┬─────────┘
       │            │
   ┌───▼────────────▼──────────────┐
   │  LaunchDarkly AI Configs      │
   │  Targeting API                │
   │  (Progressive Rollout)        │
   └───┬───────────────────────────┘
       │
       ├──────────┬──────────┐
       │          │          │
   ┌───▼───┐  ┌──▼───┐  ┌───▼────┐
   │  5%   │→ │ 25%  │→ │  50%   │→ 100%
   └───┬───┘  └──┬───┘  └───┬────┘
       │         │          │
       └─────────┴──────────┘
              ↓
  ┌────────────────────────────┐
  │  Metrics-Based Decisions   │
  │  - Auto-progress on good   │ ← Query LD metrics
  │  - Auto-rollback on bad    │
  └────────────────────────────┘
```

## Features

### 1. YAML-Driven Configuration (`ai/configs/manifest.yaml`)

Define your AI configurations and progressive rollout settings in a single manifest file:

```yaml
ai_config:
  control:
    provider: Mistral
    model: mistral-small-latest
    temperature: 0.1
    instructions: "Conservative assistant..."

  candidate:
    provider: Mistral
    model: mistral-small-latest
    temperature: 0.7
    instructions: "Intelligent assistant..."

    rollout:
      enabled: true
      stages: [5, 25, 50, 100]
      wait_time_minutes: 30
      min_samples_per_stage: 100

      auto_progress_if:
        max_error_rate: 0.05
        max_latency_p95_ms: 3000

      auto_rollback_if:
        error_rate_threshold: 0.10
        latency_increase_factor: 2.0
```

### 2. Progressive Rollout with Targeting API

Automated staged rollout using LaunchDarkly Targeting API:
- **Progressive stages**: 5% → 25% → 50% → 100% traffic allocation via weighted targeting
- **Metrics-based decisions**: Query LaunchDarkly native metrics to decide progress/wait/rollback
- **Auto-progress**: Advance to next stage when error rate ≤ 5% and latency ≤ 3000ms
- **Auto-rollback**: Immediate rollback if error rate > 10% or latency > 2x control
- **Approval gates**: GitHub Actions environment protection for production

### 3. Automated Metrics Monitoring

LaunchDarkly AI SDK automatically tracks metrics:
- AI completions count
- Error rate (success/failure tracking)
- Response latency (duration tracking)
- Token usage

### 4. Demo Chatbot Application

Flask application that:
- Uses LaunchDarkly AI SDK to fetch AI configs
- Calls Mistral AI API for responses
- Automatically tracks metrics via AI SDK tracker
- Shows variation assignment in UI

### 5. GitHub Actions CI/CD

Automated workflows:
- **Validate**: Check YAML syntax on PRs
- **Deploy Test**: Auto-deploy to test with automatic progressive rollout
- **Deploy Production**: Manual trigger with GitHub Actions approval gate

## Setup

### Prerequisites

- Python 3.11+
- LaunchDarkly account and API key
- Mistral AI API key (free tier available)
- GitHub repository (for CI/CD)

### Installation

**Option 1: Fork this repository (recommended)**

1. Fork this repository on GitHub to your own account
2. Clone your fork:

```bash
git clone https://github.com/YOUR-USERNAME/YOUR-FORK-NAME.git
cd YOUR-FORK-NAME
```

**Option 2: Clone and set new remote**

If you prefer to clone and push to your own repository:

```bash
# Clone this repository
git clone https://github.com/launchdarkly-labs/scarlett_ai_configs_ci_cd-.git
cd scarlett_ai_configs_ci_cd-

# Remove the original remote
git remote remove origin

# Add your own repository as the remote
git remote add origin https://github.com/YOUR-USERNAME/YOUR-REPO-NAME.git

# Push to your repository
git push -u origin main
```

**Install dependencies**

```bash
# Install uv (recommended package manager)
curl -LsSf https://astral.sh/uv/install.sh | sh

# Install project dependencies
uv sync
```

### Environment Variables

Create a `.env` file:

```bash
# LaunchDarkly
LD_API_KEY=api-xxxxx
LD_SDK_KEY_TEST=sdk-xxxxx
LD_SDK_KEY_PRODUCTION=sdk-xxxxx

# Mistral AI
MISTRAL_API_KEY=xxxxx

# Optional: Metrics URL for local testing
# GitHub Actions will use the METRICS_URL GitHub variable instead
METRICS_URL=http://localhost:5001

# Optional: Notifications
SLACK_WEBHOOK_URL=https://hooks.slack.com/services/xxxxx
```

### GitHub Repository Secrets (Required for CI/CD)

To enable GitHub Actions workflows to deploy and run progressive rollouts, you must configure repository secrets:

1. **Go to your repository settings:**
   ```
   https://github.com/YOUR-USERNAME/YOUR-REPO/settings/secrets/actions
   ```

2. **Click "New repository secret"** and add the following secrets:

   **Required Secrets:**
   - **Name:** `LD_API_KEY`
   - **Value:** Your LaunchDarkly API key (same value from `.env` file)
   - **Used by:** All deployment workflows

   **Optional Secrets:**
   - **Name:** `SLACK_WEBHOOK_URL`
   - **Value:** Your Slack incoming webhook URL
   - **Used by:** Rollout notifications (can be skipped if you don't want Slack alerts)

3. **Save each secret** by clicking "Add secret"

### GitHub Variables for Metrics URL (Optional - for GitHub Actions Rollouts)

For GitHub Actions to monitor progressive rollouts, it needs access to your Flask app's metrics endpoint. By default, the app runs on `localhost:5001`, which GitHub Actions can't access.

**Options:**

1. **Use ngrok for quick testing** (easiest, recommended for demos):
   ```bash
   # Install ngrok
   brew install ngrok/ngrok/ngrok

   # Sign up for free account: https://dashboard.ngrok.com/signup
   # Get your authtoken: https://dashboard.ngrok.com/get-started/your-authtoken

   # Configure ngrok with your authtoken
   ngrok authtoken YOUR_TOKEN

   # Start ngrok tunnel to your Flask app
   ngrok http 5001

   # Copy the public URL (e.g., https://abc123.ngrok.io)
   ```

   Then add as GitHub variable:
   - Go to: Settings → Secrets and variables → Actions → Variables tab
   - Name: `METRICS_URL`
   - Value: `https://abc123.ngrok.io` (your ngrok URL)

2. **Deploy Flask app publicly** (recommended for production CI/CD):
   - Deploy the Flask app to a service like Render, Fly.io, Railway, or Heroku
   - Add a GitHub **variable** (not secret) with the public URL:
     - Go to: Settings → Secrets and variables → Actions → Variables tab
     - Name: `METRICS_URL`
     - Value: `https://your-deployed-app.com`

3. **Skip progressive rollout in GitHub Actions** (simpler for testing):
   - Let GitHub Actions just deploy the AI config
   - Run progressive rollouts manually on your local machine where the Flask app is accessible

The manifest.yaml is configured to use `${METRICS_URL}` or fall back to `http://localhost:5001` for local testing.

**Why these are needed:**
- The GitHub Actions workflows (`.github/workflows/ai-validate.yml`, `ai-deploy-test.yml`, `ai-deploy-production.yml`) use these secrets to authenticate with LaunchDarkly and send notifications
- Without `LD_API_KEY`, the validation workflow will fail with "LD_API_KEY secret not configured"
- The workflows reference secrets using `${{ secrets.LD_API_KEY }}` syntax

**Security Note:** Repository secrets are encrypted and only exposed to GitHub Actions workflows. They are never visible in logs or workflow outputs.

### Setting Up Slack Notifications (Optional)

The progressive rollout system can send Slack notifications for rollout events.

**Step 1: Create a Slack Incoming Webhook**

1. Go to https://api.slack.com/apps
2. Click **"Create New App"** → Choose **"From scratch"**
3. Give it a name (e.g., "AI Config Deployments") and select your workspace
4. Go to **"Incoming Webhooks"** → Toggle **"Activate Incoming Webhooks"** to **On**
5. Click **"Add New Webhook to Workspace"**
6. Select the channel where you want notifications (e.g., `#ai-deployments`)
7. Copy the webhook URL

**Step 2: Add Webhook to Local Environment**

Add the webhook URL to your `.env` file:

```bash
SLACK_WEBHOOK_URL=https://hooks.slack.com/services/T00000000/B00000000/XXXXXXXXXXXXXXXXXXXX
```

**Step 3: Add Webhook to GitHub Secrets (for GitHub Actions)**

1. Go to your GitHub repository → **Settings** → **Secrets and variables** → **Actions**
2. Click **"New repository secret"**
3. Name: `SLACK_WEBHOOK_URL`
4. Value: Your webhook URL
5. Click **"Add secret"**

**What Gets Notified**

The system sends Slack notifications for:
- Rollout progress (advancing to each stage: 5% → 25% → 50% → 100%)
- Rollout completion (successfully reaching 100%)
- Automatic rollback (when metrics breach thresholds)

You can configure which events trigger notifications in `ai/configs/manifest.yaml`:

```yaml
notifications:
  slack_webhook_env: SLACK_WEBHOOK_URL
  on_progress:
    enabled: true    # Notify on stage progression
    channels: [slack]
  on_completion:
    enabled: true    # Notify on rollout completion
    channels: [slack]
  on_rollback:
    enabled: true    # Notify on automatic rollback
    channels: [slack]
```

## Quick Start

### Option 1: Automated End-to-End Tests (Recommended)

Run automated tests that demonstrate the complete rollout workflow with real LLM API calls:

```bash
# Terminal 1: Start the Flask demo app
cd demo-app
uv run python app.py

# Terminal 2: Run the automated tests
# Test successful rollout
uv run python tests/test_successful_rollout.py

# Test automatic rollback on regression
uv run python tests/test_rollback_on_regression.py
```

The tests will automatically:
1. Deploy AI config to LaunchDarkly
2. Generate controlled traffic with specific error rates
3. Verify the rollout system makes correct decisions
4. No UI interaction required

See [Testing the System](#testing-the-system) for detailed instructions.

### Option 2: Manual Testing with UI

If you prefer manual control:

**1. Validate Configuration**

```bash
uv run python scripts/ai_configs/validate_configs.py
```

**2. Deploy to Test Environment**

```bash
# Deploy AI Config variations to LaunchDarkly
uv run python scripts/ai_configs/deploy_from_yaml.py --env test
```

**3. Execute Progressive Rollout**

```bash
# Orchestrate progressive rollout with metrics-based decisions
uv run python scripts/ai_configs/progressive_rollout.py \
  --manifest ai/configs/manifest.yaml \
  --env test
```

**4. Run Demo Application & Generate Traffic**

```bash
cd demo-app
uv run python app.py

# Open http://localhost:5001 in your browser
# Send messages to generate metrics that will be used for rollout decisions
```

## Project Structure

```
.
├── ai/configs/
│   └── manifest.yaml                    # Master configuration
│
├── demo-app/
│   ├── app.py                          # Flask chatbot application
│   ├── templates/index.html            # Chat UI
│   └── requirements.txt                # Python dependencies
│
├── scripts/ai_configs/
│   ├── validate_configs.py             # Validate manifest.yaml
│   ├── deploy_from_yaml.py             # Deploy AI Config variations
│   ├── progressive_rollout.py          # Orchestrate progressive rollout
│   └── cleanup_project.py              # Delete LaunchDarkly project
│
├── tests/
│   ├── llm_client.py                   # HTTP client for testing
│   ├── test_successful_rollout.py      # Test successful rollout
│   └── test_rollback_on_regression.py  # Test automatic rollback
│
└── .github/workflows/
    ├── ai-validate.yml                 # Validate on PRs
    ├── ai-deploy-test.yml              # Auto-deploy to test
    └── ai-deploy-production.yml        # Deploy to production
```

## CI/CD Workflow

### Test Environment (Automatic)

1. **Developer** commits changes to `manifest.yaml`
2. **GitHub Actions** validates configuration
3. **Auto-deploy** to test environment on merge
4. **Progressive rollout** executes automatically (5% → 25% → 50% → 100%)
5. **Metrics monitoring** checks thresholds at each stage
6. **Auto-progress** if metrics are good, **auto-rollback** if metrics exceed thresholds

### Production Environment (Manual with Approval)

1. **Developer** triggers production deployment workflow
2. **GitHub Actions** requires environment approval
3. **Reviewer** approves deployment in GitHub
4. **Progressive rollout** executes (5% → 25% → 50% → 100%)
5. **Metrics monitoring** checks thresholds at each stage
6. **Auto-rollback** if error rate > 10% or latency > 2x control

##  Manifest Configuration Reference

### Project Settings

```yaml
project:
  key: ai-ci-cd-demo
  name: AI CI/CD Demo
  description: Description of your project
```

### AI Config Definition

```yaml
ai_config:
  key: support_assistant
  name: Support Assistant
  mode: agent  # or 'completion'
```

### Control Variation (Baseline)

```yaml
control:
  key: control
  name: Control
  provider: Mistral  # Mistral, OpenAI, Anthropic
  model: mistral-small-latest
  instructions: |
    Your system prompt here
  parameters:
    temperature: 0.1
    max_tokens: 1024
    top_p: 1.0
```

### Candidate Variation (New Version)

```yaml
candidate:
  key: candidate
  name: Candidate
  provider: Mistral
  model: mistral-small-latest
  instructions: |
    Your improved system prompt here
  parameters:
    temperature: 0.7
    max_tokens: 1024

  # Progressive rollout configuration
  rollout:
    enabled: true
    stages: [5, 25, 50, 100]                 # Traffic percentages
    wait_time_minutes: 30                    # Wait time between stages
    check_interval_seconds: 60               # Metrics check frequency
    min_samples_per_stage: 100               # Min samples before auto-progress

    # Auto-progress criteria (ALL must be met)
    auto_progress_if:
      max_error_rate: 0.05                   # Error rate ≤ 5%
      max_latency_p95_ms: 3000               # P95 latency ≤ 3000ms

    # Auto-rollback criteria (ANY triggers rollback)
    auto_rollback_if:
      error_rate_threshold: 0.10             # Error rate > 10%
      latency_increase_factor: 2.0           # Latency > 2x control
      error_spike_threshold: 5               # 5+ consecutive errors

    # Notifications
    notifications:
      slack_webhook_env: SLACK_WEBHOOK_URL
      on_progress:
        enabled: true
        channels: [slack]
      on_completion:
        enabled: true
        channels: [slack]
      on_rollback:
        enabled: true
        channels: [slack]
```

### Environment Configuration

```yaml
environments:
  test:
    key: test
    enabled: true
    auto_deploy: true              # Auto-deploy on merge
    require_approval: false
    sdk_key_env: LD_SDK_KEY_TEST

  production:
    key: production
    enabled: true
    auto_deploy: false             # Manual trigger only
    require_approval: true         # Requires approval
    sdk_key_env: LD_SDK_KEY_PRODUCTION

    approval:
      min_approvers: 1
      approver_roles:
        - "AI Safety Team"
        - "Product Manager"
      approval_timeout_hours: 48
```

## Scripts Reference

### Validate Configuration

```bash
python scripts/ai_configs/validate_configs.py [manifest.yaml]
```

Validates:
- YAML syntax
- Required fields
- Valid parameter ranges
- Rollout configuration
- Environment settings

### Deploy from YAML

```bash
python scripts/ai_configs/deploy_from_yaml.py --env <test|production>
```

Executes:
- Creates/updates LaunchDarkly project
- Creates/updates environment
- Deploys AI config with control and candidate variations
- Fetches and stores SDK key in .env file

### Progressive Rollout

```bash
python scripts/ai_configs/progressive_rollout.py \
  --manifest ai/configs/manifest.yaml \
  --env <test|production>
```

Orchestrates:
- Progressive rollout through configured stages (5% → 25% → 50% → 100%)
- Updates targeting via LaunchDarkly Targeting API
- Monitors metrics at each stage
- Auto-progress when metrics meet thresholds
- Auto-rollback when metrics exceed thresholds
- Sends notifications (Slack, etc.)

## Testing the System

The `tests/` directory contains automated end-to-end tests that demonstrate the complete rollout workflow with real LLM API calls.

### Complete Testing Workflow (Recommended)

To verify full functionality, run both tests in sequence. Together they validate:
- ✅ Deployment to LaunchDarkly
- ✅ Progressive rollout with auto-progression (good metrics)
- ✅ Progressive rollout with auto-rollback (bad metrics)

**Prerequisites:**
- API keys configured in `.env`
- Dependencies installed (`uv sync`)

**Step 1: Start Flask Demo App**

In Terminal 1 (keep this running):

```bash
cd demo-app
uv run python app.py
```

**Step 2: Run Test 1 - Successful Rollout**

In Terminal 2:

```bash
uv run python tests/test_successful_rollout.py
```

**Expected output:** Test should PASS with message showing rollout completed successfully with error rate ≤20%.

**Step 3: Clean Up (optional but recommended)**

Clean the project between tests to start fresh:

```bash
uv run python scripts/ai_configs/cleanup_project.py
```

**Step 4: Run Test 2 - Rollback on Regression**

```bash
uv run python tests/test_rollback_on_regression.py
```

**Expected output:** Test should PASS with message showing system detected regression (error rate >30%) and triggered rollback.

**What This Validates:**

- **Test 1** verifies the system correctly auto-progresses through stages (5% → 25% → 50% → 100%) when metrics are good
- **Test 2** verifies the system correctly auto-rolls back to 100% control when metrics breach thresholds

Both tests deploy AI configs, generate controlled traffic, and verify metrics-based decisions work as expected.

### Automated Tests (Detailed Instructions)

These tests make actual Mistral API calls through the Flask demo app and verify the progressive rollout system.

**Step 1: Clean slate (optional)**

If you want to test from scratch, delete the LaunchDarkly project first:

```bash
uv run python scripts/ai_configs/cleanup_project.py
```

**Step 2: Start the Flask demo app**

In one terminal:

```bash
cd demo-app
uv run python app.py
```

Keep this running while you run the tests.

**Step 3: Run the tests**

In another terminal, run either or both tests:

```bash
# Test 1: Successful progressive rollout
# - Generates traffic with 10% error rate (below 20% threshold)
# - Should progress through all stages: 5% → 25% → 50% → 100%
uv run python tests/test_successful_rollout.py

# Test 2: Automatic rollback on regression
# - Starts with good metrics, then introduces 50% error rate
# - Should detect regression and automatically rollback to 100% control
uv run python tests/test_rollback_on_regression.py
```

Each test will:
1. Clear the local metrics cache
2. Deploy the AI config to the test environment
3. Generate controlled traffic with specific error rates
4. Verify the rollout system makes correct decisions (progress or rollback)

For more details on what these tests do, see [Testing section in BLOG.md](BLOG.md#testing-the-rollout-system).

### Manual Testing

If you prefer to test manually:

**Step 1: Validate and Deploy**

```bash
# Validate manifest
uv run python scripts/ai_configs/validate_configs.py

# Deploy AI Config variations
uv run python scripts/ai_configs/deploy_from_yaml.py --env test
```

**Step 2: Start Demo App**

```bash
# In one terminal, start the demo app
cd demo-app
uv run python app.py

# Open http://localhost:5001 and send messages to generate metrics
```

**Important Notes:**

- **SDK Key Updates:** If you deleted and recreated the LaunchDarkly project (via `cleanup_project.py`), the SDK keys in your `.env` file will be outdated. The deployment script automatically updates `.env` with new SDK keys, but you must restart the Flask app to pick them up.

- **Restarting the App:** If you see "Error posting diagnostic event: HTTP error 401 (invalid SDK key)", kill the Flask process and restart it:
  ```bash
  # Kill Flask processes
  pkill -9 -f "app.py"

  # Restart the app
  cd demo-app
  uv run python app.py
  ```

- **Port Already in Use:** If you see "Port 5001 is in use", kill existing processes first:
  ```bash
  lsof -ti:5001 | xargs kill -9
  ```

**Step 3: Execute Progressive Rollout**

```bash
# In another terminal, run progressive rollout
uv run python scripts/ai_configs/progressive_rollout.py \
  --manifest ai/configs/manifest.yaml \
  --env test

# The script will:
# - Progress through stages (5% → 25% → 50% → 100%)
# - Monitor metrics at each stage
# - Auto-progress when error rate ≤ 20% with ≥ 5 samples
# - Auto-rollback if error rate > 30%
```

### Testing GitHub Actions CI/CD Workflows

The above tests validate the core rollout logic locally. To test the complete CI/CD pipeline with GitHub Actions:

#### Test 1: Automatic Test Environment Deployment

This tests the workflow that automatically deploys and rolls out to the test environment when you push changes to `main`.

**Prerequisites:**
- GitHub repository set up (forked or own repo)
- GitHub secrets configured: `LD_API_KEY`, `MISTRAL_API_KEY`, `LD_SDK_KEY_TEST`
- Flask demo app running somewhere to generate traffic (or configure GitHub Actions to run it)

**Steps:**

1. Make a change to `ai/configs/manifest.yaml` (e.g., adjust temperature or instructions)
2. Commit and push to a feature branch:
   ```bash
   git checkout -b test-auto-rollout
   # Edit ai/configs/manifest.yaml
   git add ai/configs/manifest.yaml
   git commit -m "Test: Update AI config temperature"
   git push origin test-auto-rollout
   ```

3. Create a pull request to `main` branch on GitHub
4. Verify the validation workflow runs: `.github/workflows/ai-validate.yml`
5. Merge the PR to `main`
6. Watch the test deployment workflow: `.github/workflows/ai-deploy-test.yml`

**Expected Behavior:**
- ✅ Workflow validates manifest syntax
- ✅ Workflow deploys AI config to LaunchDarkly test environment
- ✅ Workflow runs `progressive_rollout.py`
- ✅ Rollout progresses through stages (5% → 25% → 50% → 100%)
- ✅ Slack notification sent (if configured)

**How to Verify:**
- Check GitHub Actions tab for workflow run
- Check LaunchDarkly UI for test environment targeting rules
- Check Slack channel for notifications

#### Test 2: Production Deployment with Approval

This tests the production workflow with approval gates.

**Prerequisites:**
- Test environment deployment successful
- GitHub secrets configured: `LD_SDK_KEY_PRODUCTION`
- Production environment configured in GitHub (Settings → Environments → production)
- Reviewers configured for production environment

**Steps:**

1. Go to GitHub → Actions tab
2. Select "Deploy AI Config to Production" workflow
3. Click "Run workflow" → Select `main` branch → Run
4. GitHub will pause and request approval from designated reviewers
5. Reviewer goes to Actions → Click on the waiting workflow → Review deployment → Approve
6. Workflow continues and deploys to production
7. Progressive rollout executes with production thresholds

**Expected Behavior:**
- ✅ Workflow waits for approval before deploying
- ✅ After approval, deploys to LaunchDarkly production environment
- ✅ Runs `progressive_rollout.py` with production settings
- ✅ Rollout progresses or rolls back based on production metrics
- ✅ Slack notifications sent for each stage

**How to Verify:**
- Check GitHub Actions shows "Waiting for approval" then "Approved"
- Check LaunchDarkly production environment targeting
- Monitor production traffic and metrics
- Verify Slack notifications

#### Test 3: Rollback Scenario via GitHub Actions

To test that the GitHub Actions workflow correctly handles rollbacks:

1. Intentionally configure bad settings in `manifest.yaml`:
   ```yaml
   candidate:
     # ... other settings
     rollout:
       auto_rollback_if:
         error_rate_threshold: 0.05  # Very low threshold to trigger rollback
   ```

2. Push changes and deploy via GitHub Actions
3. The rollout should detect high error rate and automatically rollback

**Expected Behavior:**
- ✅ Deployment starts normally
- ✅ Progressive rollout begins
- ✅ System detects error rate > threshold
- ✅ Automatic rollback triggers
- ✅ Targeting returns to 100% control
- ✅ Slack alert sent about rollback

#### Troubleshooting GitHub Actions

**Workflow doesn't trigger:**
- Check `.github/workflows/ai-deploy-test.yml` trigger conditions
- Ensure changes were made to `ai/configs/**` path
- Verify you pushed to `main` branch

**Workflow fails with "No such file":**
- Check GitHub secrets are configured correctly
- Verify file paths in workflow YAML

**Rollout doesn't progress:**
- Check that metrics are being generated (traffic to demo app)
- Verify LaunchDarkly SDK keys are correct
- Check rollout thresholds in manifest.yaml

**Approval not required:**
- Verify production environment is configured in GitHub Settings
- Check environment protection rules include required reviewers

## Emergency Procedures

### Manual Rollback

If progressive rollout auto-rollback doesn't trigger, you can manually rollback by setting targeting to 100% control:

```bash
# View current targeting
curl -X GET \
  "https://app.launchdarkly.com/api/v2/projects/ai-ci-cd-demo/ai-configs/support_assistant/targeting/production" \
  -H "Authorization: $LD_API_KEY" \
  -H "LD-API-Version: beta"

# Manually set to 100% control via LaunchDarkly UI or API
# Or stop the progressive_rollout.py script - it will rollback automatically on exit
```

## Metrics Integration

### Demo App Metrics

The Flask demo app uses LaunchDarkly AI SDK tracker to automatically record metrics:

```python
from ldai.client import LDAIClient
from ldai.tracker import TokenUsage

# Get agent config with tracker
agent_config = ai_client.agent(
    LDAIAgentConfig(key="support_assistant", default_value=default_value),
    context
)

# Use tracker to record metrics
tracker = agent_config.tracker

# Track latency
completion = tracker.track_duration_of(call_mistral_api)

# Track success or error
if completion.success:
    tracker.track_success()
else:
    tracker.track_error()

# Track token usage
tracker.track_tokens(TokenUsage(total=tokens, input=input_tokens, output=output_tokens))
```

### Integration in Your App

The LaunchDarkly AI SDK automatically handles metric tracking:

```python
from ldai.client import LDAIClient, LDAIAgentConfig
from ldclient import Context, Config, LDClient

# Initialize clients
ld_client = LDClient(config=Config(sdk_key))
ai_client = LDAIClient(ld_client)

# Get agent configuration with built-in tracker
context = Context.builder(user_id).kind("user").build()
agent_config = ai_client.agent(
    LDAIAgentConfig(key="support_assistant", default_value=default),
    context
)

# Metrics are automatically sent to LaunchDarkly
# and used for progressive rollout decisions
```

## Security Best Practices

1. **Never commit secrets**: Use `.env` files and `.gitignore`
2. **Use separate SDK keys**: Different keys for test and production
3. **Require approvals**: Enable `require_approval: true` for production pipelines
4. **Set up monitoring**: Configure Slack/email notifications
5. **Test rollbacks**: Practice emergency rollback procedures
6. **Limit API key permissions**: Use minimal required permissions
7. **Rotate keys regularly**: Implement key rotation policy

## Learning Resources

- [LaunchDarkly AI Configs Documentation](https://docs.launchdarkly.com)
- [Mistral AI API Documentation](https://docs.mistral.ai)
- [Progressive Delivery Best Practices](https://progressivedelivery.com)
- [Feature Flag CI/CD Patterns](https://martinfowler.com/articles/feature-toggles.html)
