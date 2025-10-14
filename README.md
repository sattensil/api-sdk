# AI CI/CD Demo with LaunchDarkly

A complete CI/CD system for deploying AI model configurations with progressive rollout, automated metrics monitoring, and approval workflows.

##  Overview

This project demonstrates a production-ready approach to deploying AI model changes using:

- **YAML-driven Configuration**: Version-controlled AI config definitions in Git
- **Progressive Rollout**: Automated staged rollout (5% → 25% → 50% → 100%)
- **Metrics-based Decisions**: Auto-progress or rollback based on performance metrics
- **Approval Workflows**: LaunchDarkly approval integration for production deployments
- **GitHub Actions CI/CD**: Automated validation, deployment, and rollout orchestration
- **Demo Application**: Flask chatbot that generates real metrics for validation

##  Architecture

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
       │        │  Approval   │ ← LaunchDarkly approval workflow
       │        │   Request   │
       │        └───┬─────────┘
       │            │
   ┌───▼────────────▼──────┐
   │  LaunchDarkly         │
   │  AI Configs API       │
   └───┬───────────────────┘
       │
       ├──────────┬──────────┐
       │          │          │
   ┌───▼───┐  ┌──▼───┐  ┌───▼────┐
   │  5%   │→ │ 25%  │→ │  50%   │→ 100%
   └───────┘  └──────┘  └────────┘
                    ↓
              ┌──────────────┐
              │   Metrics    │ ← Auto-progress or rollback
              │  Monitoring  │
              └──────────────┘
```

##  Features

### 1. YAML-Driven Configuration (`ai/configs/manifest.yaml`)

Define your AI configurations, rollout strategies, and approval requirements in a single manifest file:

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
      stages: [5, 25, 50, 100]
      wait_time_minutes: 30
      auto_progress_if:
        max_error_rate: 0.05
        max_latency_p95_ms: 3000
      auto_rollback_if:
        error_rate_threshold: 0.10
        latency_increase_factor: 2.0
```

### 2. Progressive Rollout Orchestration

Automated staged rollout with configurable thresholds:
- **Auto-progress**: Move to next stage when metrics meet criteria
- **Auto-rollback**: Revert to control if metrics degrade
- **Notifications**: Slack/email alerts at each stage

### 3. Metrics Monitoring

Real-time metrics analysis comparing control vs candidate:
- Response latency (p95)
- Error rate
- User satisfaction
- Completion rate
- Cost per request

### 4. Demo Chatbot Application

Flask application that:
- Uses LaunchDarkly SDK to fetch AI configs
- Calls Mistral AI API for responses
- Tracks metrics for each request
- Shows variation assignment in UI

### 5. GitHub Actions CI/CD

Three workflows for complete automation:
- **Validate**: Check YAML syntax on PRs
- **Deploy Test**: Auto-deploy to test environment
- **Deploy Production**: Manual trigger with approval workflow

##  Setup

### Prerequisites

- Python 3.11+
- LaunchDarkly account and API key
- Mistral AI API key (free tier available)
- GitHub repository (for CI/CD)

### Installation

```bash
# Install uv (recommended package manager)
curl -LsSf https://astral.sh/uv/install.sh | sh

# Clone and install dependencies
git clone <your-repo>
cd cicd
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

# Optional: Notifications
SLACK_WEBHOOK_URL=https://hooks.slack.com/services/xxxxx
```

##  Quick Start

### 1. Validate Configuration

```bash
uv run python scripts/ai_configs/validate_configs.py
```

### 2. Deploy to Test Environment

```bash
uv run python scripts/ai_configs/deploy_from_yaml.py --env test
```

### 3. Run Demo Application

```bash
cd demo-app
uv run python app.py

# Open http://localhost:5000 in your browser
```

### 4. Start Progressive Rollout

```bash
uv run python scripts/ai_configs/progressive_rollout.py --env test
```

### 5. Monitor Metrics

```bash
uv run python scripts/ai_configs/monitor_metrics.py --env test --report
```

### 6. Emergency Rollback (if needed)

```bash
uv run python scripts/ai_configs/rollback.py --env test --reason "High error rate"
```

##  Project Structure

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
│   ├── deploy_from_yaml.py             # Deploy to LaunchDarkly
│   ├── progressive_rollout.py          # Orchestrate staged rollout
│   ├── monitor_metrics.py              # Analyze performance metrics
│   ├── request_approval.py             # Create approval request
│   ├── check_approval.py               # Poll approval status
│   └── rollback.py                     # Emergency rollback
│
└── .github/workflows/
    ├── ai-validate.yml                 # Validate on PRs
    ├── ai-deploy-test.yml              # Auto-deploy to test
    └── ai-deploy-production.yml        # Deploy to production
```

##  CI/CD Workflow

### Test Environment (Automatic)

1. **Developer** commits changes to `manifest.yaml`
2. **GitHub Actions** validates configuration
3. **Auto-deploy** to test environment on merge
4. **Progressive rollout** starts automatically
5. **Metrics monitoring** tracks performance
6. **Auto-progress** or **auto-rollback** based on thresholds

### Production Environment (Manual with Approval)

1. **Developer** triggers production deployment workflow
2. **Approval request** created in LaunchDarkly
3. **AI Safety Team** reviews and approves
4. **Deployment** executes after approval
5. **Progressive rollout** with production safeguards
6. **Continuous monitoring** with instant rollback capability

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
```

### Rollout Strategy

```yaml
rollout:
  enabled: true
  stages: [5, 25, 50, 100]              # Traffic percentages
  wait_time_minutes: 30                  # Wait between stages
  min_samples_per_stage: 100            # Min data points

  # Auto-progress conditions (ALL must be met)
  auto_progress_if:
    max_error_rate: 0.05                # < 5% errors
    max_latency_p95_ms: 3000            # < 3s p95 latency
    min_satisfaction_rate: 0.80         # > 80% satisfaction
    min_completion_rate: 0.95           # > 95% completion

  # Auto-rollback triggers (ANY can trigger)
  auto_rollback_if:
    error_rate_threshold: 0.10          # > 10% errors
    latency_increase_factor: 2.0        # 2x worse latency
    satisfaction_drop_threshold: 0.15   # Satisfaction drops > 15%
    error_spike_threshold: 5            # 5 consecutive errors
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

##  Scripts Reference

### Validate Configuration

```bash
python scripts/ai_configs/validate_configs.py [manifest.yaml]
```

Checks:
- YAML syntax
- Required fields
- Valid parameter ranges
- Rollout configuration
- Environment settings

### Deploy from YAML

```bash
python scripts/ai_configs/deploy_from_yaml.py --env <test|production>
```

Creates/updates:
- LaunchDarkly project
- Environment
- AI config
- Control variation
- Candidate variation

### Progressive Rollout

```bash
python scripts/ai_configs/progressive_rollout.py --env <test|production>
```

Orchestrates:
- Staged rollout execution
- Metrics monitoring between stages
- Auto-progress decisions
- Auto-rollback on failures
- Notifications

### Monitor Metrics

```bash
# Get decision
python scripts/ai_configs/monitor_metrics.py --env production

# Get detailed report
python scripts/ai_configs/monitor_metrics.py --env production --report
```

Analyzes:
- Error rates
- Latency (p95, mean, median)
- User satisfaction
- Completion rates
- Control vs candidate comparison

### Emergency Rollback

```bash
python scripts/ai_configs/rollback.py --env production --reason "Description"
```

Instantly:
- Sets targeting to 100% control
- Sends emergency notifications
- Logs rollback event

##  Testing the System

### 1. Run Local Validation

```bash
# Validate manifest
uv run python scripts/ai_configs/validate_configs.py

# Should output:  Validation PASSED
```

### 2. Deploy to Test

```bash
# Deploy AI configs
uv run python scripts/ai_configs/deploy_from_yaml.py --env test

# Start demo app
cd demo-app
uv run python app.py
```

### 3. Test Progressive Rollout

```bash
# In a separate terminal, start rollout
uv run python scripts/ai_configs/progressive_rollout.py --env test

# Use the demo app to generate traffic
# Open http://localhost:5000 and send messages
```

### 4. Monitor Progress

```bash
# Check metrics
uv run python scripts/ai_configs/monitor_metrics.py --env test --report
```

##  Emergency Procedures

### Immediate Rollback

```bash
# Rollback without confirmation (for scripts)
python scripts/ai_configs/rollback.py --env production --confirm --reason "Emergency"

# With confirmation prompt
python scripts/ai_configs/rollback.py --env production
# Type 'ROLLBACK' to confirm
```

### Check Current Status

```bash
# View current targeting configuration
curl -X GET \
  "https://app.launchdarkly.com/api/v2/projects/ai-ci-cd-demo/ai-configs/support_assistant" \
  -H "Authorization: $LD_API_KEY" \
  -H "LD-API-Version: beta"
```

##  Metrics Integration

### Demo App Metrics

The Flask demo app automatically tracks:

```python
ld_client.track("ai_response", context, {
    "latency_ms": 1234,
    "variation": "candidate",
    "model": "mistral-small-latest",
    "temperature": 0.7,
    "success": True,
    "message_length": 50,
    "response_length": 200
})
```

### Custom Metrics in Your App

Integrate metrics tracking in your production application:

```python
import ldclient
from ldclient import Context

# Initialize LaunchDarkly client
ldclient.set_config(Config(sdk_key))
ld_client = ldclient.get()

# Get AI config
context = Context.builder(user_id).kind("user").build()
ai_config = ld_client.variation("support_assistant", context, default_config)

# Use the config with your AI provider...
# Then track metrics:

ld_client.track("ai_response", context, {
    "latency_ms": latency,
    "variation": ai_config.get('_ldMeta', {}).get('variationKey'),
    "success": True,
    "error_rate": 0.0
})
```

##  Security Best Practices

1. **Never commit secrets**: Use `.env` files and `.gitignore`
2. **Use separate SDK keys**: Different keys for test and production
3. **Require approvals**: Enable `require_approval: true` for production
4. **Set up monitoring**: Configure Slack/email notifications
5. **Test rollbacks**: Practice emergency rollback procedures
6. **Limit API key permissions**: Use minimal required permissions
7. **Rotate keys regularly**: Implement key rotation policy

##  Learning Resources

- [LaunchDarkly AI Configs Documentation](https://docs.launchdarkly.com)
- [Mistral AI API Documentation](https://docs.mistral.ai)
- [Progressive Delivery Best Practices](https://progressivedelivery.com)
- [Feature Flag CI/CD Patterns](https://martinfowler.com/articles/feature-toggles.html)

##  Contributing

Contributions welcome! Please:

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Test thoroughly
5. Submit a pull request

##  License

MIT License - see LICENSE file for details

##  Support

- GitHub Issues: Report bugs or request features
- Documentation: Check the docs in this README
- Examples: See `ai/configs/manifest.yaml` for configuration examples

##  Version History

### v2.0.0 (Current)
- Complete rewrite with manifest-driven approach
- Progressive rollout orchestration
- Metrics-based auto-progress/rollback
- LaunchDarkly approval integration
- Demo Flask chatbot application
- GitHub Actions CI/CD workflows

### v1.0.0 (Legacy)
- Interactive demo script
- Manual configuration
- Basic API integration

---

**Built with LaunchDarkly + Mistral AI**
