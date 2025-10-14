#!/usr/bin/env python3
"""
AI Chatbot Demo Application
Demonstrates AI config deployment with real metrics generation using LaunchDarkly AI SDK
"""
import os
import uuid
from flask import Flask, render_template, request, jsonify
from flask_cors import CORS
import ldclient
from ldclient.config import Config
from ldclient import Context
from ldai.client import LDAIClient, LDAIAgentConfig, LDAIAgentDefaults
from ldai.tracker import TokenUsage
from mistralai.client import MistralClient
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
if not MISTRAL_API_KEY:
    raise ValueError("MISTRAL_API_KEY environment variable required")

mistral_client = MistralClient(api_key=MISTRAL_API_KEY)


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
            model_name='mistral-small-latest',
            provider_name='mistral',
            instructions='You are a helpful customer support assistant.',
            model_parameters={'temperature': 0.7, 'max_tokens': 1024}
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
        parameters = agent_config.model.parameters or {}
        temperature = parameters.get('temperature', 0.7)
        max_tokens = parameters.get('max_tokens', 1024)

        # Get instructions from agent config
        instructions = agent_config.instructions or 'You are a helpful assistant.'

        # Build messages
        messages = [
            {"role": "system", "content": instructions},
            {"role": "user", "content": user_message}
        ]

        # Track metrics with the agent tracker
        tracker = agent_config.tracker

        def call_mistral():
            return mistral_client.chat(
                model=model_name,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens
            )

        # Track duration and get response
        try:
            completion = tracker.track_duration_of(call_mistral)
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
            raise e

        ai_response = completion.choices[0].message.content

        # Get variation key from tracker metadata
        variation_key = getattr(tracker, '_variation_key', 'unknown')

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


@app.route('/health', methods=['GET'])
def health():
    """Health check endpoint"""
    return jsonify({
        "status": "healthy",
        "ld_initialized": ld_client.is_initialized()
    })


if __name__ == '__main__':
    port = int(os.getenv('PORT', 5001))

    print("🤖 AI Chatbot Demo Starting...")
    print(f"   LaunchDarkly SDK Key: {LD_SDK_KEY[:20]}...")
    print(f"   Mistral API configured: {'✓' if MISTRAL_API_KEY else '✗'}")
    print(f"\nOpen http://localhost:{port} in your browser")
    print("=" * 60)

    app.run(debug=True, host='0.0.0.0', port=port)
