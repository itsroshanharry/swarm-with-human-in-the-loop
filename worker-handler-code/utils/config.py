# config.py
"""Configuration settings for the swarm-based multi-agent workflow."""

import os
from botocore.config import Config
from dotenv import load_dotenv
from strands.models import BedrockModel
# Note: For Azure OpenAI, LiteLLM is the recommended approach

# === CONFIGURATION CONSTANTS ===
TRACE_FILE = "trace_log.txt"
CODE_FILE = "developer_code.txt"

S3_LOGGING_BUCKET = "swarm-async-logs"
S3_LOGGING_PREFIX = "swarm_executions"

# Load environment variables first
load_dotenv()

# Load from environment variables
KNOWLEDGE_BASE_ID = os.getenv("KNOWLEDGE_BASE_ID")
AWS_REGION = os.getenv("AWS_REGION", "us-east-1")  # Default fallback

# AWS Bedrock configuration
COMMON_CONFIG = Config(
    connect_timeout=60,
    read_timeout=600,
    retries={"max_attempts": 5, "mode": "adaptive"}
)

# Model instances
BEDROCK = BedrockModel(
    model_id="anthropic.claude-3-5-sonnet-20240620-v1:0", 
    region_name="us-east-1", 
    boto_client_config=COMMON_CONFIG
)

BEDROCK_NOVA = BedrockModel(
    model_id="amazon.nova-pro-v1:0", 
    region_name="us-east-1", 
    max_tokens=16000,
    boto_client_config=COMMON_CONFIG
)

BEDROCK_CLAUDE = BedrockModel(
    model_id="arn:aws:bedrock:us-east-1:286005841604:inference-profile/us.anthropic.claude-sonnet-4-20250514-v1:0",
    region_name="us-east-1",
    temperature=0.7,
    max_tokens=32000,
    boto_client_config=COMMON_CONFIG
)

BEDROCK_CLAUDE3 = BedrockModel(
    model_id="arn:aws:bedrock:us-east-1:286005841604:inference-profile/us.anthropic.claude-sonnet-4-20250514-v1:0",
    region_name="us-east-1",
    temperature=0.9,
    max_tokens=65000,
    boto_client_config=COMMON_CONFIG
)

BEDROCK_CLAUDE1 = BedrockModel(
    model_id="arn:aws:bedrock:us-east-1:286005841604:inference-profile/us.anthropic.claude-sonnet-4-20250514-v1:0",
    region_name="us-east-1",
    temperature=0,
    max_tokens=65000,
    boto_client_config=COMMON_CONFIG
)

BEDROCK_CLAUDE4 = BedrockModel(
    model_id="arn:aws:bedrock:us-east-1:286005841604:inference-profile/us.anthropic.claude-sonnet-4-20250514-v1:0",
    region_name="us-east-1",
    temperature=0.2,
    max_tokens=36000,
    boto_client_config=COMMON_CONFIG
)

BEDROCK_CLAUDE45 = BedrockModel(
    model_id="us.anthropic.claude-sonnet-4-5-20250929-v1:0",
    region_name="us-east-1",
    temperature=0,
    max_tokens=64000,
    boto_client_config=COMMON_CONFIG
)

BEDROCK_CLAUDE2 = BedrockModel(
    model_id="arn:aws:bedrock:us-east-1:286005841604:inference-profile/us.anthropic.claude-sonnet-4-20250514-v1:0",
    region_name="us-east-1",
    temperature=0.2,
    max_tokens=65000,
    boto_client_config=COMMON_CONFIG
)
