# voicebot.py — Pipecat voicebot + MCP tools via OCI Generative AI Gateway
#
# What this file does
# - STT (Deepgram) -> OCI GenAI (via OpenAI-compatible gateway) -> TTS (Cartesia)
# - Tools are discovered dynamically from an MCP server (stdio): `python mcpsrvr.py`
# - Keeps gateway-safe streaming wrapper and tool_call_id compatibility shim
# - Uses forked OCI GenAI gateway with streaming tool-calls support
#
# Requirements:
#   pip install "pipecat-ai[openai]" "pipecat-ai[mcp]" python-dotenv loguru
#
# .env example:
#   DEEPGRAM_API_KEY=...
#   CARTESIA_API_KEY=...
#   CARTESIA_VOICE_ID=71a7ad14-091c-4e8e-a314-022ece01c121
#   CUSTOM_LLM_API_KEY=ocigenerativeai
#   CUSTOM_LLM_BASE_URL=http://localhost:8088/v1
#   CUSTOM_LLM_MODEL_NAME=cohere.command-latest
#   # Optional: if your gateway dislikes stream_options, set:
#   # GATEWAY_STRIP_STREAM_OPTIONS=1
#   # Optional MCP overrides:
#   # MCP_SERVER_CMD=/path/to/python
#   # MCP_SERVER_ARGS=/abs/or/relative/path/to/mcp1.py
#
# OCI GenAI Gateway (models.yaml):
#   tool_call: true
#   stream_tool_call: true
#
# References:
# - MCPClient usage / register_tools(): docs.pipecat.ai (MCPClient)  [see chat citations]
# - OpenAILLMService base_url for OpenAI-compatible backends         [see chat citations]
# - OCI GenAI Gateway: https://github.com/shjanjua/OCI_GenAI_access_gateway

import os
import sys
import json
import base64
import asyncio
import pathlib
import types
from datetime import datetime, timezone

import httpx
from dotenv import load_dotenv
from loguru import logger

# Pipecat framework
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.runner import PipelineRunner
from pipecat.pipeline.task import PipelineTask

from pipecat.frames.frames import (
    LLMRunFrame,
    FunctionCallResultProperties,
)

from pipecat.processors.aggregators.openai_llm_context import OpenAILLMContext

# Tools / function-calling
from pipecat.adapters.schemas.function_schema import FunctionSchema
from pipecat.adapters.schemas.tools_schema import ToolsSchema
from pipecat.services.llm_service import FunctionCallParams

# Services
from pipecat.services.openai.llm import OpenAILLMService
from pipecat.services.deepgram.stt import DeepgramSTTService
from pipecat.services.cartesia.tts import CartesiaTTSService

# MCP
from pipecat.services.mcp_service import MCPClient
from mcp import StdioServerParameters

# Transports & VAD
from pipecat.transports.base_transport import BaseTransport, TransportParams
from pipecat.transports.daily.transport import DailyParams
from pipecat.audio.vad.silero import SileroVADAnalyzer
from pipecat.runner.types import RunnerArguments
from pipecat.runner.utils import create_transport

# ------------------------------------------------------------------------------
# ENV
# ------------------------------------------------------------------------------
load_dotenv(override=True)

# ------------------------------------------------------------------------------
# Transport params
# ------------------------------------------------------------------------------
transport_params = {
    "daily": lambda: DailyParams(
        audio_in_enabled=True,
        audio_out_enabled=True,
        vad_analyzer=SileroVADAnalyzer(),
    ),
    "webrtc": lambda: TransportParams(
        audio_in_enabled=True,
        audio_out_enabled=True,
        vad_analyzer=SileroVADAnalyzer(),
    ),
}

# ------------------------------------------------------------------------------
# Gateway compatibility shim
# The gateway expects tool_call_id to be base64(JSON) with:
#   {"name": "<function_name>", "arguments": "<JSON STRING>"}
# We must ensure this even for MCP-registered handlers.
# ------------------------------------------------------------------------------
def _is_base64(s: str) -> bool:
    try:
        base64.b64decode(s, validate=True)
        return True
    except Exception:
        return False

def _encode_gateway_tool_id(func_name: str, args_obj: dict) -> str:
    payload = {"name": func_name, "arguments": json.dumps(args_obj, separators=(",", ":"))}
    return base64.b64encode(json.dumps(payload, separators=(",", ":")).encode("utf-8")).decode("ascii")

def _fix_tool_call_id_for_gateway(params: FunctionCallParams):
    # If the id isn't already base64, re-encode it to the format the gateway expects.
    if not _is_base64(params.tool_call_id):
        params.tool_call_id = _encode_gateway_tool_id(params.function_name, dict(params.arguments or {}))

# ------------------------------------------------------------------------------
# Example local tools (kept for reference; NOT registered by default)
# If you want to keep using any of these alongside MCP, register them after MCP.
# ------------------------------------------------------------------------------
async def tool_get_current_time(params: FunctionCallParams):
    _fix_tool_call_id_for_gateway(params)
    result = {"utc_time": datetime.now(timezone.utc).isoformat()}
    props = FunctionCallResultProperties(run_llm=True)
    await params.result_callback(result, properties=props)

async def tool_send_sms(params: FunctionCallParams):
    _fix_tool_call_id_for_gateway(params)
    to = params.arguments.get("to")
    message = params.arguments.get("message")
    logger.info(f"[send_sms] -> to={to} msg={message!r}")
    props = FunctionCallResultProperties(run_llm=True)
    await params.result_callback({"status": "queued", "to": to}, properties=props)

async def tool_execute_sql(params: FunctionCallParams):
    _fix_tool_call_id_for_gateway(params)
    sql = params.arguments.get("sql")
    logger.info(f"[execute_sql] -> {sql}")
    props = FunctionCallResultProperties(run_llm=True)
    await params.result_callback({"rows": [], "summary": "Executed (stub)."}, properties=props)

async def tool_call_voicebot(params: FunctionCallParams):
    _fix_tool_call_id_for_gateway(params)
    phone_number = params.arguments.get("phone_number")
    context = params.arguments.get("context", "")
    logger.info(f"[call_voicebot] -> {phone_number} context='{context[:80]}...'")
    props = FunctionCallResultProperties(run_llm=True)
    await params.result_callback({"status": "initiated", "to": phone_number}, properties=props)

def _build_tools_schema() -> ToolsSchema:
    get_current_time = FunctionSchema(
        name="get_current_time",
        description="Get the current UTC time as an ISO 8601 string.",
        properties={},
        required=[],
    )
    send_sms = FunctionSchema(
        name="send_sms",
        description="Send a concise SMS to a phone number.",
        properties={
            "to": {"type": "string", "description": "E.164 number like +447700900123"},
            "message": {"type": "string", "description": "SMS body (<= 320 chars)"},
        },
        required=["to", "message"],
    )
    execute_sql = FunctionSchema(
        name="execute_sql",
        description="Execute a read-only SQL query against Autonomous Database 23ai.",
        properties={"sql": {"type": "string", "description": "SELECT-only SQL statement"}},
        required=["sql"],
    )
    call_voicebot = FunctionSchema(
        name="call_voicebot",
        description="Place an outbound call from a voicebot to a phone number with context.",
        properties={
            "phone_number": {"type": "string", "description": "E.164 number like +447700900123"},
            "context": {"type": "string", "description": "Brief call purpose/context for the agent"},
        },
        required=["phone_number"],
    )
    return ToolsSchema(standard_tools=[get_current_time, send_sms, execute_sql, call_voicebot])

# ------------------------------------------------------------------------------
# Safe streaming wrapper for gateway (handles truncated SSE without crashing)
# ------------------------------------------------------------------------------
class GatewaySafeOpenAIService(OpenAILLMService):
    def build_chat_completion_params(self, params_from_context):
        params = super().build_chat_completion_params(params_from_context)
        # Optional: some proxies dislike stream_options; allow stripping via env
        if os.getenv("GATEWAY_STRIP_STREAM_OPTIONS", "").strip() == "1":
            params.pop("stream_options", None)
        return params

    async def get_chat_completions(self, params_from_context):
        # Get the underlying AsyncStream from the base implementation
        stream = await super().get_chat_completions(params_from_context)

        async def _safe_iter():
            try:
                async for chunk in stream:
                    yield chunk
            except httpx.RemoteProtocolError as e:
                # Typical when the proxy closes SSE without [DONE]; treat as end-of-stream
                logger.warning(f"{self}: SSE truncated by upstream: {e}. Treating as end-of-stream.")
            except Exception:
                # Bubble up unexpected errors
                raise

        return _safe_iter()

# ------------------------------------------------------------------------------
# MCP integration
#   - Spawns your MCP server via stdio (defaults to python mcp1.py).
#   - Registers all MCP tools on the LLM.
#   - Ensures tool_call_id is encoded for the gateway even for MCP handlers by
#     wrapping llm.register_function().
# ------------------------------------------------------------------------------
async def setup_mcp_tools(llm: OpenAILLMService) -> ToolsSchema:
    # Wrap llm.register_function so any handler (including MCP-registered)
    # will encode tool_call_id for the OCI gateway before returning results.
    orig_register = llm.register_function

    def _register_with_gateway_shim(self, name: str, handler):
        async def wrapped(params: FunctionCallParams):
            _fix_tool_call_id_for_gateway(params)
            return await handler(params)
        return orig_register(name, wrapped)

    # Monkey-patch the instance method
    llm.register_function = types.MethodType(_register_with_gateway_shim, llm)

    # Resolve MCP server command/args
    project_root = pathlib.Path(__file__).resolve().parent
    default_script = str((project_root / "mcpsrvr.py").resolve())

    server_cmd = os.getenv("MCP_SERVER_CMD", sys.executable)
    server_args = os.getenv("MCP_SERVER_ARGS", default_script)

    # If args is a space-separated string, split; else allow comma/semicolon too
    if isinstance(server_args, str):
        # Simple heuristic: if the path contains spaces, keep as one arg.
        args_list = [server_args]
    else:
        args_list = list(server_args)

    logger.info(f"Starting MCP server via stdio: {server_cmd} {args_list[0]}")

    mcp = MCPClient(
        server_params=StdioServerParameters(
            command=server_cmd,
            args=args_list,
            env=None,  # inject secrets for your MCP server here if needed
        )
    )

    # Discover tools from MCP and register them on the LLM
    tools_schema = await mcp.register_tools(llm)  # returns ToolsSchema
    logger.info(f"MCP registered {len(tools_schema.standard_tools)} tool(s).")
    return tools_schema

# ------------------------------------------------------------------------------
# Run bot
# ------------------------------------------------------------------------------
async def run_bot(transport: BaseTransport, runner_args: RunnerArguments):
    logger.info("Starting voicebot with OCI Generative AI via OpenAI-compatible gateway + MCP tools...")

    # STT / TTS
    stt = DeepgramSTTService(api_key=os.getenv("DEEPGRAM_API_KEY"))
    tts = CartesiaTTSService(
        api_key=os.getenv("CARTESIA_API_KEY"),
        voice_id=os.getenv("CARTESIA_VOICE_ID", "71a7ad14-091c-4e8e-a314-022ece01c121"),
    )

    # LLM (OCI GenAI via OpenAI-compatible gateway)
    llm = GatewaySafeOpenAIService(
        api_key=os.getenv("CUSTOM_LLM_API_KEY", "ocigenerativeai"),
        base_url=os.getenv("CUSTOM_LLM_BASE_URL"),  # OCI GenAI gateway URL
        model=os.getenv("CUSTOM_LLM_MODEL_NAME", "cohere.command-latest"),
        params=OpenAILLMService.InputParams(
            temperature=0.2,
            # Extra OpenAI params merged into request if needed
            extra={},
        ),
        retry_on_timeout=True,
        retry_timeout_secs=15.0,
    )

    # --- MCP: discover/register tools from your server ---
    mcp_tools = await setup_mcp_tools(llm)

    # (Optional) Keep your local example tools too — uncomment to add them
    # llm.register_function("get_current_time", tool_get_current_time)
    # llm.register_function("send_sms",        tool_send_sms)
    # llm.register_function("execute_sql",     tool_execute_sql)
    # llm.register_function("call_voicebot",   tool_call_voicebot)
    # local_tools = _build_tools_schema()
    # merged_tools = ToolsSchema(standard_tools=(mcp_tools.standard_tools + local_tools.standard_tools))

    # Conversation context + tools
    system_prompt = (
        "You are a helpful, friendly voice assistant. Keep responses concise and conversational. "
        "You have access to external tools exposed by an MCP server—call them when helpful. "
        "After each tool call, summarize results for voice. "
        "Never invent tool outputs—only report what tools returned."
    )

    # Use MCP tools (or merged_tools if you enabled local tools above)
    tools = mcp_tools
    messages = [{"role": "system", "content": system_prompt}]
    context = OpenAILLMContext(messages=messages, tools=tools)
    context_aggregator = llm.create_context_aggregator(context)

    # Pipeline
    pipeline = Pipeline([
        transport.input(),
        stt,
        context_aggregator.user(),     # add transcript to context
        llm,                           # tool calling happens here
        tts,
        transport.output(),
        context_aggregator.assistant() # persist assistant/tool outputs
    ])

    task = PipelineTask(
        pipeline,
        idle_timeout_secs=runner_args.pipeline_idle_timeout_secs,
    )

    # Events
    @transport.event_handler("on_client_connected")
    async def on_client_connected(transport, client):
        logger.info("Client connected, starting conversation.")
        context.messages.append({"role": "system", "content": "Please introduce yourself to the user."})
        await task.queue_frames([LLMRunFrame()])

    @transport.event_handler("on_client_disconnected")
    async def on_client_disconnected(transport, client):
        logger.info("Client disconnected.")
        await task.cancel()

    # Run
    runner = PipelineRunner(handle_sigint=runner_args.handle_sigint)
    await runner.run(task)

async def bot(runner_args: RunnerArguments):
    transport = await create_transport(runner_args, transport_params)
    await run_bot(transport, runner_args)

if __name__ == "__main__":
    from pipecat.runner.run import main
    main()
