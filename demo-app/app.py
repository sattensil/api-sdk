#!/usr/bin/env python3
"""
AI Chatbot Demo Application
Demonstrates AI config deployment with real metrics generation using LaunchDarkly AI SDK
"""
import os
import uuid
import json
import time
import fcntl
from pathlib import Path
from flask import Flask, render_template, request, jsonify
from flask_cors import CORS
import ldclient
from ldclient.config import Config
from ldclient import Context
from ldai.client import LDAIClient, LDAIAgentConfig, LDAIAgentDefaults, ModelConfig, ProviderConfig
from ldai.tracker import TokenUsage
from mistralai import Mistral
from openai import OpenAI
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

app = Flask(__name__)
CORS(app)

# Initialize LaunchDarkly
LD_SDK_KEY = os.getenv("LD_SDK_KEY", os.getenv("LD_SDK_KEY_TEST"))
if not LD_SDK_KEY:
    raise ValueError("LD_SDK_KEY or LD_SDK_KEY_TEST environment variable required")

ldclient.set_config(Config(LD_SDK_KEY))
ld_client = ldclient.get()
ai_client = LDAIClient(ld_client)

# Initialize Mistral
MISTRAL_API_KEY = os.getenv("MISTRAL_API_KEY")
mistral_client = Mistral(api_key=MISTRAL_API_KEY) if MISTRAL_API_KEY else None

# Initialize OpenAI
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
openai_client = OpenAI(api_key=OPENAI_API_KEY) if OPENAI_API_KEY else None

if not mistral_client and not openai_client:
    raise ValueError("Either MISTRAL_API_KEY or OPENAI_API_KEY environment variable required")


@app.route('/')
def index():
    """Serve the chat interface"""
    return render_template('index.html')


@app.route('/chat', methods=['POST'])
def chat():
    """Handle chat requests"""
    data = request.json
    user_message = data.get('message', '')
    user_id = data.get('user_id', str(uuid.uuid4()))

    if not user_message:
        return jsonify({"error": "Message required"}), 400

    try:
        # Create LD context
        context = Context.builder(user_id).kind("user").name(f"User {user_id[:8]}").build()

        # Default agent config if LaunchDarkly is unavailable
        default_value = LDAIAgentDefaults(
            enabled=True,
            model=ModelConfig(
                name='mistral-small-latest',
                parameters={'temperature': 0.7, 'max_tokens': 256}
            ),
            provider=ProviderConfig(name='mistral'),
            instructions='You are a helpful customer support assistant.'
        )

        # Get agent config from LaunchDarkly
        agent_config = ai_client.agent(
            LDAIAgentConfig(
                key="support_assistant",
                default_value=default_value,
            ),
            context
        )

        if not agent_config.enabled:
            return jsonify({"error": "AI Config is disabled"}), 503

        # Get model configuration
        model_name = agent_config.model.name
        temperature = agent_config.model.get_parameter('temperature') or 0.7
        max_tokens = agent_config.model.get_parameter('max_tokens') or 1024
        provider_name = agent_config.provider.name.lower() if agent_config.provider else 'mistral'

        # Get instructions from agent config
        instructions = agent_config.instructions or 'You are a helpful assistant.'

        # Build messages
        messages = [
            {"role": "system", "content": instructions},
            {"role": "user", "content": user_message}
        ]

        # Track metrics with the agent tracker
        tracker = agent_config.tracker

        # Infer variation name from config parameters
        # Candidate: temp=0.7, Control: temp=0.1
        variation_key = 'candidate' if temperature >= 0.5 else 'control'

        # Define provider-specific API call
        def call_llm():
            if provider_name == 'openai' and openai_client:
                return openai_client.chat.completions.create(
                    model=model_name,
                    messages=messages,
                    temperature=temperature,
                    max_tokens=max_tokens
                )
            elif provider_name == 'mistral' and mistral_client:
                return mistral_client.chat.complete(
                    model=model_name,
                    messages=messages,
                    temperature=temperature,
                    max_tokens=max_tokens
                )
            else:
                raise ValueError(f"Provider '{provider_name}' not configured or not supported")

        # Track duration and get response
        error_occurred = False
        try:
            completion = tracker.track_duration_of(call_llm)
            tracker.track_success()

            # Track token usage if available
            if hasattr(completion, 'usage') and completion.usage:
                usage = completion.usage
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
            # Only save metrics for candidate variation (we're testing candidate vs control)
            if variation_key == 'candidate':
                _save_local_metrics(variation_key, error_occurred)

        ai_response = completion.choices[0].message.content

        # Get latency from tracker
        latency_ms = getattr(tracker, '_duration_ms', 0)

        return jsonify({
            "response": ai_response,
            "variation": variation_key,
            "model": model_name,
            "latency_ms": round(latency_ms, 2),
            "user_id": user_id
        })

    except Exception as e:
        print(f"Error: {e}")
        return jsonify({"error": f"Error processing request: {str(e)}"}), 500


def _save_local_metrics(variation_key: str, error: bool):
    """Save metrics locally for progressive rollout monitoring"""
    try:
        metrics_dir = Path(__file__).parent.parent / '.metrics_cache'
        metrics_dir.mkdir(exist_ok=True)

        env = os.getenv('LD_SDK_KEY', '').split('-')[0]  # Extract env from SDK key
        metrics_file = metrics_dir / f"test_{variation_key}.json"

        # Use file locking to prevent race conditions
        with open(metrics_file, 'a+') as f:
            # Acquire exclusive lock
            fcntl.flock(f.fileno(), fcntl.LOCK_EX)

            try:
                # Read existing data
                f.seek(0)
                content = f.read()
                if content:
                    data = json.loads(content)
                else:
                    data = {'total': 0, 'success': 0, 'errors': 0, 'events': []}

                # Update metrics
                data['total'] += 1
                if error:
                    data['errors'] += 1
                else:
                    data['success'] += 1

                data['events'].append({
                    'timestamp': time.time(),
                    'error': error,
                    'variation': variation_key
                })

                # Write updated data
                f.seek(0)
                f.truncate()
                json.dump(data, f, indent=2)
            finally:
                # Release lock
                fcntl.flock(f.fileno(), fcntl.LOCK_UN)
    except Exception as e:
        print(f"Warning: Could not save local metrics: {e}")


@app.route('/health', methods=['GET'])
def health():
    """Health check endpoint"""
    return jsonify({
        "status": "healthy",
        "ld_initialized": ld_client.is_initialized()
    })


@app.route('/metrics/<variation_key>', methods=['GET'])
def get_metrics(variation_key):
    """Expose metrics for progressive rollout monitoring"""
    try:
        metrics_dir = Path(__file__).parent.parent / '.metrics_cache'
        metrics_file = metrics_dir / f"test_{variation_key}.json"

        if not metrics_file.exists():
            return jsonify({
                "total": 0,
                "success": 0,
                "errors": 0,
                "events": []
            })

        with open(metrics_file, 'r') as f:
            data = json.load(f)

        return jsonify(data)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


if __name__ == '__main__':
    port = int(os.getenv('PORT', 5001))

    print("🤖 AI Chatbot Demo Starting...")
    print(f"   LaunchDarkly SDK Key: {LD_SDK_KEY[:20]}...")
    print(f"   Mistral API configured: {'✓' if MISTRAL_API_KEY else '✗'}")
    print(f"   OpenAI API configured: {'✓' if OPENAI_API_KEY else '✗'}")
    print(f"\nOpen http://localhost:{port} in your browser")
    print("=" * 60)

    app.run(debug=True, host='0.0.0.0', port=port)
