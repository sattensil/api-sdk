# Progressive Rollouts for AI Model Deployments: Testing AI Changes Like Code

## The Problem

Deploying AI model changes is fundamentally different from deploying code. A prompt that works perfectly in testing can hallucinate in production. Temperature adjustments affect response quality in ways that don't surface until real users interact with the system. Unlike traditional software bugs that either crash or don't, AI failures are **probabilistic**—a model works fine for 95% of requests and produces garbage for the other 5%.

The industry standard for handling this is progressive rollouts: deploy the change to 5% of traffic, monitor real metrics, auto-progress if metrics look good, auto-rollback if they don't. It's the same strategy Google uses for Search updates and Netflix uses for recommendation algorithm changes. But those teams built custom infrastructure for it over years.

**This repo packages that infrastructure into something you can fork and run today.**

## What This Gives You

### 1. Declarative AI Configuration in YAML

Your AI models, prompts, and parameters live in version-controlled `ai/configs/manifest.yaml`:

```yaml
ai_config:
  key: support_assistant

  control:
    provider: Mistral
    model: mistral-small-latest
    temperature: 0.1
    max_tokens: 256
    instructions: |
      You are a conservative, helpful customer support assistant.
      Keep answers concise and professional.

  candidate:
    provider: Mistral
    model: mistral-small-latest
    temperature: 0.7
    max_tokens: 1024
    instructions: |
      You are an intelligent, helpful customer support assistant.
      Provide detailed, contextual responses.

    rollout:
      enabled: true
      stages: [5, 25, 50, 100]
      min_samples_per_stage: 5

      auto_progress_if:
        max_error_rate: 0.20  # Auto-advance if ≤20% errors

      auto_rollback_if:
        error_rate_threshold: 0.30  # Auto-rollback if >30% errors
```

Commit changes to this file. The deployment pipeline runs automatically.

### 2. Automated Progressive Rollout Orchestration

The `progressive_rollout.py` script handles deployment with real-time metrics monitoring:

1. **Deploy to 5%**: Updates LaunchDarkly targeting to route 5% of traffic to candidate variation
2. **Monitor**: Watches real-time error rates and request counts from your application
3. **Decide**: After collecting minimum samples (5 by default), checks metrics against thresholds
4. **Auto-progress**: If error rate ≤20%, advances to next stage (5% → 25% → 50% → 100%)
5. **Auto-rollback**: If error rate >30%, immediately rolls back to 100% control

Decisions are **completion-based**, not time-based. The system waits for 5 candidate requests to complete, then makes a decision. This is faster than waiting arbitrary time intervals and more statistically sound with small sample sizes.

### 3. Production-Grade Testing Infrastructure

The `tests/` directory includes end-to-end tests that validate the complete rollout workflow with **real LLM API calls**:

#### Test 1: Successful Rollout (`test_successful_rollout.py`)

**What it does:**
- Deploys AI config to fresh LaunchDarkly test environment
- Automatically restarts Flask app to pick up new SDK keys
- Generates traffic with 0% error rate (all successful requests)
- Verifies system auto-progresses through all stages: 5% → 25% → 50% → 100%
- Uses **OpenAI gpt-4o-mini** for reliable, fast responses

**How it works:**
- Makes actual HTTP requests to Flask app at `localhost:5001`
- Flask app calls LaunchDarkly AI SDK to get config (model, temperature, instructions)
- Flask app infers variation from temperature (≥0.5 = candidate, <0.5 = control)
- Only saves metrics for **candidate requests** (not control) to speed up test
- At 5% rollout, ~20 total requests yields ~1 candidate request (5% allocation)
- After 5 candidate samples with 0% error rate, auto-progresses to 25%
- Repeats until reaching 100%

**Expected result:** ✅ PASS with 0% error rate, ~15 total requests

#### Test 2: Rollback on Regression (`test_rollback_on_regression.py`)

**What it does:**
- Deploys AI config to fresh LaunchDarkly test environment
- Starts with low error rate to pass Stage 1 (5%)
- Escalates to high error rate at Stage 2 (25%) via concurrent API requests
- Verifies system detects >30% errors and automatically rolls back

**How it works:**
- First 10 requests: Sequential with no delays (pass Stage 1 quickly)
- After request 10: Sends 5 concurrent requests per iteration to overwhelm API rate limits
- Concurrent requests trigger real Mistral API errors (429 rate limit, timeouts)
- Errors tracked in `.metrics_cache/test_candidate.json`
- When error rate exceeds 30%, rollout script detects and rolls back to 100% control

**Expected result:** ✅ PASS after Stage 1 completes, then rollback at Stage 2

**Why this test is hard:** Triggering real API errors reliably is challenging. Mistral's free tier has generous rate limits, so even without delays, requests often succeed. The solution: send 5 concurrent requests per iteration after the first 10 successful requests. This creates a traffic spike that triggers rate limiting.

#### Running the Tests

Both tests handle infrastructure automatically:

1. **Delete existing LaunchDarkly project** (if present) via `/api/v2/projects/{projectKey}`
2. **Deploy fresh AI config** to test environment via `deploy_from_yaml.py`
3. **Kill all Flask processes** using `pkill -9 -f "app.py"`
4. **Restart Flask app** with new SDK key from updated `.env`
5. **Generate traffic** and monitor rollout decisions
6. **Verify outcome**: successful progression or rollback

**To run:**

```bash
# Test 1: Successful rollout (OpenAI, ~15 requests, 0% errors)
uv run python tests/test_successful_rollout.py

# Test 2: Rollback on regression (Mistral, concurrent requests trigger errors)
uv run python tests/test_rollback_on_regression.py
```

**Key testing insights:**

- **Candidate-only metrics**: At 5% rollout, 95% of requests go to control. To get 5 candidate samples requires ~100 total requests. Solution: only save metrics for candidate variation, ignore control.
- **SDK key rotation**: Each test deletes and recreates the LaunchDarkly project, generating fresh SDK keys. Flask must restart to pick them up, otherwise it uses stale keys and gets 401 errors.
- **Process management**: Multiple Flask instances can run simultaneously if not killed properly. Tests use `pkill -9 -f "app.py"` to ensure clean slate.
- **Real LLM calls**: No mocking. Tests make actual API calls to OpenAI/Mistral through the Flask app, tracking real token usage, latency, and errors.

### 4. LaunchDarkly Integration via Targeting API

Uses LaunchDarkly's Targeting API with semantic patches to update rollout weights:

```python
payload = {
    "environmentKey": self.environment,
    "instructions": [
        {
            "kind": "updateFallthroughVariationOrRollout",
            "rolloutWeights": {
                control_id: control_weight * 1000,
                candidate_id: candidate_percentage * 1000
            }
        }
    ]
}
```

**Why Targeting API instead of Release Pipelines?**

LaunchDarkly has a Release Pipelines feature that automates progressive rollouts for feature flags. But it only works with flags, not AI Configs. This repo uses the Targeting API directly to update `rolloutWeights` on an AI Config's targeting rules.

Weights are in thousandths: `5000` = 5%, `25000` = 25%.

### 5. Metrics Tracking with LaunchDarkly AI SDK

The Flask demo app tracks metrics using LaunchDarkly's AI SDK:

```python
tracker = agent_config.tracker

# Infer variation from temperature (candidate: ≥0.5, control: <0.5)
variation_key = 'candidate' if temperature >= 0.5 else 'control'

def call_llm():
    if provider_name == 'openai':
        return openai_client.chat.completions.create(...)
    elif provider_name == 'mistral':
        return mistral_client.chat.complete(...)

error_occurred = False
try:
    completion = tracker.track_duration_of(call_llm)
    tracker.track_success()

    if hasattr(completion, 'usage') and completion.usage:
        token_usage = TokenUsage(
            input=usage.prompt_tokens,
            output=usage.completion_tokens,
            total=usage.total_tokens
        )
        tracker.track_tokens(token_usage)
except Exception as e:
    tracker.track_error()
    error_occurred = True
    raise e
finally:
    # Only save metrics for candidate variation
    if variation_key == 'candidate':
        _save_local_metrics(variation_key, error_occurred)
```


**Local metrics cache:** Metrics are saved to `.metrics_cache/test_candidate.json` for rollout monitoring. LaunchDarkly's analytics has this data too, but the local cache lets the rollout script make real-time decisions without waiting for analytics aggregation (which can take minutes).

### 6. User Routing Consistency

LaunchDarkly hashes the user context to ensure the same user always sees the same variation. If user `abc-123` gets routed to candidate at 5% rollout, they'll stay on candidate through 25%, 50%, 100%.

This prevents users from experiencing inconsistent behavior as rollout percentages increase. The hash is stable because it's based on `user ID + variation key`, not the rollout percentage.

## Implementation Details

### Metrics-Based Decision Making

The rollout script checks metrics after collecting minimum samples (5 by default). At each check:

```python
def _check_metrics(self, current_percentage: int) -> str:
    candidate_metrics = self._get_candidate_metrics()

    if not candidate_metrics:
        return "wait"

    total_events = candidate_metrics.get('total', 0)
    error_events = candidate_metrics.get('errors', 0)
    error_rate = error_events / total_events if total_events > 0 else 0

    # Need minimum samples before making decisions
    if total_events < min_samples:
        return "wait"

    # Check rollback conditions first (highest priority)
    if error_rate > auto_rollback_threshold:
        return "rollback"

    # Check auto-progress conditions
    if error_rate <= auto_progress_threshold:
        return "progress"

    return "wait"
```

**Why loose thresholds?** 20% to progress, 30% to rollback seems high, but it's intentional. At small sample sizes (5 requests), a single error is 20%. Tighter thresholds (5%/10%) would be too sensitive and trigger false rollbacks.

As sample sizes increase at later stages (25%, 50%), the thresholds become more statistically meaningful.

### GitHub Actions Workflows

- `.github/workflows/validate.yml` - Validates manifest syntax on every PR
- `.github/workflows/deploy-test.yml` - Auto-deploys to test environment on merge to main
- `.github/workflows/deploy-production.yml` - Manual production deployment with approval gates

**To test the full CI/CD pipeline:**

1. **Auto-deploy to test**: Push changes to `ai/configs/manifest.yaml` to `main` branch. GitHub Actions automatically validates, deploys, and runs progressive rollout to test environment.

2. **Production deployment with approval**: Manually trigger the production workflow from GitHub Actions. It waits for reviewer approval, then deploys and runs progressive rollout to production.

3. **Rollback via GitHub Actions**: Configure low error thresholds in manifest, push changes, and watch the workflow automatically detect high error rates and trigger rollback.

Verify by checking GitHub Actions tab, LaunchDarkly UI targeting rules, and Slack notifications (if configured).

## Getting Started

### 1. Fork or Clone

```bash
# Option 1: Fork on GitHub, then clone your fork
git clone https://github.com/YOUR-USERNAME/YOUR-FORK-NAME.git

# Option 2: Clone and change remote
git clone https://github.com/launchdarkly-labs/scarlett_ai_configs_ci_cd-.git
cd scarlett_ai_configs_ci_cd-
git remote remove origin
git remote add origin https://github.com/YOUR-USERNAME/YOUR-REPO.git
git push -u origin main
```

### 2. Set Up Environment

Create `.env` with your API keys:

```bash
LD_API_KEY=your-launchdarkly-api-key
LD_SDK_KEY_TEST=your-test-sdk-key
LD_SDK_KEY_PRODUCTION=your-production-sdk-key
MISTRAL_API_KEY=your-mistral-api-key
OPENAI_API_KEY=your-openai-api-key
```

Update `ai/configs/manifest.yaml` with your project key and AI config settings.

### 2.5. Configure GitHub Repository Secrets (Required for CI/CD)

For GitHub Actions workflows to run successfully, you must add repository secrets:

1. Go to: `https://github.com/YOUR-USERNAME/YOUR-REPO/settings/secrets/actions`
2. Click "New repository secret"
3. Add these secrets:
   - **Name:** `LD_API_KEY` | **Value:** Your LaunchDarkly API key (from `.env`)
   - **Name:** `SLACK_WEBHOOK_URL` | **Value:** Your Slack webhook URL (optional)

Without `LD_API_KEY`, the GitHub Actions validation workflow will fail with "LD_API_KEY secret not configured".

### 3. Deploy and Test

```bash
# Deploy to test environment
uv run python scripts/ai_configs/deploy_from_yaml.py --env test

# Run progressive rollout
uv run python scripts/ai_configs/progressive_rollout.py \
  --manifest ai/configs/manifest.yaml \
  --env test

# In another terminal, start demo app
cd demo-app
uv run python app.py
```

Open http://localhost:5001 and send chat messages. The rollout script monitors metrics and auto-progresses through stages.

**Important: SDK Key Updates**

If you deleted and recreated the LaunchDarkly project (via `cleanup_project.py`), the SDK keys in `.env` will be outdated. The deployment script updates `.env` automatically, but you must restart the Flask app:

```bash
# Kill Flask processes if you see "HTTP error 401 (invalid SDK key)"
pkill -9 -f "app.py"

# Restart the app
cd demo-app
uv run python app.py
```

### Configuring METRICS_URL for GitHub Actions (Optional)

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
   - Go to: `Settings → Secrets and variables → Actions → Variables tab`
   - Name: `METRICS_URL`
   - Value: `https://abc123.ngrok.io` (your ngrok URL)

2. **Deploy Flask app publicly** (recommended for production CI/CD):
   - Deploy the Flask app to a service like Render, Fly.io, Railway, or Heroku
   - Add a GitHub **variable** (not secret) with the public URL:
     - Go to: `Settings → Secrets and variables → Actions → Variables tab`
     - Name: `METRICS_URL`
     - Value: `https://your-deployed-app.com`

3. **Skip progressive rollout in GitHub Actions** (simpler for testing):
   - Let GitHub Actions just deploy the AI config
   - Run progressive rollouts manually on your local machine where the Flask app is accessible

The manifest.yaml is configured to use `${METRICS_URL}` or fall back to `http://localhost:5001` for local testing.

### 4. Set Up Slack Notifications (Optional)

1. Go to https://api.slack.com/apps and create a new app
2. Enable Incoming Webhooks, select channel (e.g., `#ai-deployments`)
3. Copy webhook URL and add to `.env`:

```bash
SLACK_WEBHOOK_URL=https://hooks.slack.com/services/T00000000/B00000000/XXXXXXXXXXXXXXXXXXXX
```

4. Add as GitHub repository secret for Actions integration

5. Configure in `manifest.yaml`:

```yaml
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

## What I'd Do Differently

### Use Data Export for Metrics Instead of Local Cache

The current implementation writes metrics to `.metrics_cache/test_candidate.json` locally. This works for testing but isn't realistic for production.

**The issue:** There's no direct API to query tracking/monitoring metrics from LaunchDarkly. The AI SDK sends events when you call `tracker.track_success()` and `tracker.track_error()`, but those go to LaunchDarkly's analytics platform. There's no endpoint that returns "give me error rate for variation X in the last 5 minutes."

**Production approach:**

1. Set up LaunchDarkly Data Export destination (Google Pub/Sub, Amazon Kinesis, Azure Event Hubs)
2. Stream all LaunchDarkly events to that destination
3. Run a consumer that aggregates metrics (error counts, latency percentiles)
4. Have rollout script query those aggregated metrics

I didn't want infrastructure overhead while building/testing this repo, so I used the local cache. It's simple and works for demonstration purposes.

### Add Latency Percentile Tracking

Current implementation only tracks error rate. Latency matters too—if your new model is 3x slower, you want to know before rolling to 100%.

The manifest has a `latency_increase_factor` threshold defined, but the monitoring code doesn't check it yet. You'd need to track p50, p95, p99 latency for both control and candidate, then compare them. Percentiles are tricky with small sample sizes, so this probably only makes sense at 25%+ rollout.

### Support Multiple AI Configs Per Repo

Right now the manifest assumes one AI config per project. If you have multiple chatbots or assistants, you'd need separate manifests or a different repo structure. The scripts could be extended to handle a list of configs and deploy them all in parallel.

### Better Notification Handling

The notification code sends to Slack if you configure a webhook, but doesn't integrate with PagerDuty or other alerting systems. Also doesn't send rich messages (metric graphs, links to LaunchDarkly).

### GitHub Approvals vs LaunchDarkly Approvals

The production workflow uses GitHub environment protection for approvals. When you trigger the production deployment workflow, GitHub pauses and waits for a designated reviewer to approve before running.

I considered using LaunchDarkly's Approvals API instead. It would create approval requests in the LaunchDarkly UI, making approvals visible in the same platform where your AI configs live, integrated with LaunchDarkly's audit trail.

**GitHub environment protection** is more streamlined. The deployment workflow already lives in GitHub Actions, and most teams doing CI/CD use GitHub's approval mechanisms. It's simpler and doesn't require additional API calls or coordination.

**LaunchDarkly approvals** make sense if:
- Your organization has compliance requirements that everything related to AI model changes must be tracked in LaunchDarkly
- Your approval workflow needs to check LaunchDarkly-specific data (who last modified the AI config, current rollout status)
- You're not using GitHub Actions and need a platform-agnostic approval system

The advantage of LaunchDarkly approvals is they're linked to specific resources (AI configs, flags, environments) and integrate with LaunchDarkly's RBAC and custom roles. The full audit trail lives in the same system as your feature management.

For this repo, GitHub environment protection is good enough. If you need LaunchDarkly approvals, the API is straightforward: `POST /api/v2/approval-requests` before triggering deployment.

## When to Use This

This is most useful when you're making **significant model changes** where the risk of production issues is real:

- Switching providers (OpenAI → Anthropic → Mistral)
- Changing model versions (GPT-4 → GPT-4 Turbo → GPT-4o)
- Major prompt rewrites
- Temperature adjustments that affect response style
- Context window changes

Also relevant if you're in a **regulated industry** or working on **high-stakes applications** (healthcare, finance) where you need documented testing and rollback procedures.

## Next: Real-Time Evaluation Metrics as the Test

The current system uses **error rate** as the primary rollout decision metric. This is a blunt instrument—it catches catastrophic failures (exceptions, timeouts, rate limits) but doesn't measure **AI quality**.

A model can have 0% error rate while producing useless responses.

### The Vision: Automated Quality Evaluation

The next evolution is using **real-time evaluation metrics** to drive rollout decisions:

**Accuracy**: Does the response contain factually correct information?
**Relevance**: Does it actually answer the user's question?
**Safety**: Does it avoid harmful, biased, or inappropriate content?
**Conciseness**: Is it appropriately detailed for the context?
**Tone**: Does it match the desired style (professional, friendly, technical)?

Instead of checking `error_rate <= 0.20`, the rollout script would check:

```python
if (accuracy_score >= 0.85 and
    relevance_score >= 0.80 and
    safety_score >= 0.95):
    return "progress"

if (accuracy_score < 0.70 or
    relevance_score < 0.60 or
    safety_score < 0.90):
    return "rollback"
```

### How It Works

**1. LaunchDarkly AI Evaluations**

LaunchDarkly is building AI evaluation features that let you define evaluators (LLM-as-judge, rule-based, custom models) and run them automatically on AI responses in production.

**2. Evaluation Results as Metrics**

Evaluation scores get tracked alongside error rates and latency:

```python
# After getting AI response
evaluation_result = ai_client.evaluate(
    response=ai_response,
    prompt=user_message,
    evaluators=['accuracy', 'relevance', 'safety']
)

tracker.track_evaluation(evaluation_result)
```

**3. Rollout Decisions Based on Quality**

The progressive rollout script queries evaluation metrics from LaunchDarkly (via Data Export or a future Evaluations API):

```python
candidate_evals = get_evaluation_metrics('candidate')

accuracy = candidate_evals.get('accuracy', {}).get('mean', 0)
relevance = candidate_evals.get('relevance', {}).get('mean', 0)
safety = candidate_evals.get('safety', {}).get('mean', 0)

if all([accuracy >= 0.85, relevance >= 0.80, safety >= 0.95]):
    return "progress"

if any([accuracy < 0.70, relevance < 0.60, safety < 0.90]):
    return "rollback"
```

### Why This Matters

**Current state:** You can deploy a prompt change that reduces error rate from 5% to 2%, so the system auto-progresses to 100%. But the new prompt produces vague, unhelpful responses. Users are frustrated, but there's no technical error to detect.

**With evaluations:** The rollout script detects that `relevance_score` dropped from 0.85 to 0.65. It automatically rolls back at the 5% stage, preventing the bad change from reaching most users.

This transforms progressive rollouts from **"did it crash?"** to **"is it actually better?"**

### Multi-Armed Bandits and Dynamic Allocation

Once evaluation metrics are available, the fixed rollout stages (5% → 25% → 50% → 100%) can be replaced with **dynamic traffic allocation** based on which variation is actually performing better.

If candidate is clearly winning on all metrics, jump from 5% to 60%. If it's only marginally better, progress slowly. If control is winning, stop the rollout entirely.

This requires:
- **Evaluation framework** to score AI responses automatically
- **Bandit algorithm** (Thompson sampling, UCB1) to allocate traffic dynamically
- **Statistical significance testing** to ensure differences are real, not noise

LaunchDarkly's AI evaluation features will provide the foundation for this. Once available, adding bandit logic to this repo is straightforward—replace the fixed stages with adaptive allocation.

## The Bottom Line

AI model changes are inherently risky. You can't fully test them in staging because production traffic is different. Progressive rollouts let you **deploy changes safely** by treating production as the final testing ground, with automatic rollback when things go wrong.

This repo gives you that capability today, with the testing infrastructure to prove it works.

When LaunchDarkly's evaluation features launch, this same infrastructure will power **quality-driven rollouts**—where the system doesn't just check if the model crashed, but whether it's actually producing better responses.

---

The code is on GitHub. Open issues or PRs if you find bugs or have improvements.
