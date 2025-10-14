# AI Configs Cookbook - Current Status

## ✅ What Works

### Setup
- **`scripts/setup/improved_setup.py`** - Based on working agents-demo patterns
  - Creates project, environment, AI config, model config
  - Creates main and control variations using agent mode structure
  - Sets up initial targeting (100% control)
  - Uses correct LaunchDarkly model config keys

### Testing
- **`scripts/test/mock_demo.py`** - Mock test (no API calls needed)
  - Tests complete workflow logic
  - All 7/7 steps pass
  
### Individual Scripts
- **`scripts/ai_configs/publish_variation.py`** - Create/update variations
- **`scripts/ai_configs/update_targeting.py`** - Update rollout percentages
- **`scripts/rollout_controller.py`** - Progressive rollout controller
- **`scripts/setup/fetch_sdk_keys.py`** - Get SDK keys
- **`scripts/debug/api_debug.py`** - Debug API issues

### GitHub Actions
- **`.github/workflows/ci-ai-configs.yml`** - Validates and publishes on push
- **`.github/workflows/cd-rollout.yml`** - Manual/scheduled rollouts
- **`.github/workflows/aicookbook-minimal.yml`** - All-in-one cookbook

## ⚠️ Known Issues

### Interactive Demo
- **`scripts/demo/interactive_demo.py`** - Has API compatibility issues
  - Environment creation fails (payload format)
  - SDK keys parsing error
  - Variation creation uses old message-based format
  - **Recommendation**: Use improved setup + individual scripts instead

## 🔑 Key Learnings from agents-demo

1. **Agent Mode Structure**: Use `instructions` + `tools` instead of `messages`
2. **Model Config Keys**: Use LaunchDarkly format like `OpenAI.gpt-4o-mini-2024-07-18`
3. **Semantic Patch**: Use `application/json; domain-model=launchdarkly.semanticpatch` for targeting
4. **Rate Limiting**: Add delays between API calls
5. **Error Handling**: Check for 409 (already exists) and handle gracefully

## 📋 Recommended Workflow

### Initial Setup
```bash
export LD_ACCESS_TOKEN="your-token"
uv sync
uv run scripts/setup/improved_setup.py
```

### Verify Setup
```bash
uv run scripts/debug/api_debug.py
```

### Test Rollout
```bash
# Get variation keys from the setup output
uv run scripts/ai_configs/update_targeting.py \
  --candidate support_assistant__gpt-4o-mini__<timestamp> \
  --control support_assistant__control \
  --percent 5
```

### GitHub Actions
1. Set repository secrets: `LD_ACCESS_TOKEN`, `LD_PROJECT_KEY`, `LD_CONFIG_KEY`, `LD_ENV_KEY`
2. Push changes to `ai/configs/**` to trigger CI
3. Use CD workflow for manual rollouts

## 🚀 Next Steps

1. Fix interactive demo to use agent mode structure
2. Update all scripts to use proper model config keys
3. Add more comprehensive error handling
4. Add retry logic for API calls
5. Add validation for variation keys before targeting updates

