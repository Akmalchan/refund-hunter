"""Shared plumbing for all agents: chat protocol, ASI:One LLM, card helpers."""
from __future__ import annotations

import asyncio
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Awaitable, Callable
from uuid import uuid4

from dotenv import load_dotenv
from openai import OpenAI
from uagents import Agent, Context, Protocol
from uagents_core.contrib.protocols.chat import (
    AgentContent,
    ChatAcknowledgement,
    ChatMessage,
    EndSessionContent,
    MetadataContent,
    TextContent,
    chat_protocol_spec,
)
from uagents_core.contrib.protocols.chat.cards import (
    CardResponse,
    extract_card_response,
)

load_dotenv(Path(__file__).parent / ".env")

ROOT = Path(__file__).parent
MENTION = re.compile(r"@agent1[0-9a-z]+\s*")

_llm = OpenAI(base_url="https://api.asi1.ai/v1", api_key=os.environ.get("ASI_ONE_API_KEY", ""))
MODEL = os.environ.get("ASI_MODEL", "asi1-mini")


def clean(text: str) -> str:
    """Drop the '@agent1…' mention ASI:One prepends."""
    return MENTION.sub("", text or "").strip()


async def llm(system: str, user: str, json_mode: bool = False, max_tokens: int = 1200) -> str:
    """Call ASI:One (OpenAI-compatible). Runs in a thread so the agent loop never blocks."""

    def _call() -> str:
        kwargs = {}
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}
        r = _llm.chat.completions.create(
            model=MODEL,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            max_tokens=max_tokens,
            temperature=0.3,
            **kwargs,
        )
        return str(r.choices[0].message.content or "").strip()

    return await asyncio.wait_for(asyncio.to_thread(_call), timeout=60)


def parse_json(text: str) -> dict | None:
    """Best-effort JSON extraction (handles ```json fences and leading prose)."""
    if not text:
        return None
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except json.JSONDecodeError:
        return None


def chat_msg(*parts: AgentContent | str, end: bool = False) -> ChatMessage:
    content: list[AgentContent] = [TextContent(text=p) if isinstance(p, str) else p for p in parts]
    if end:
        content.append(EndSessionContent())
    return ChatMessage(content=content, msg_id=uuid4(), timestamp=datetime.now(timezone.utc))


# Handler signature: (ctx, sender, text, card_response, raw_msg) -> list of content parts (or None)
Handler = Callable[[Context, str, str, CardResponse | None, ChatMessage], Awaitable[list | None]]


def build_agent(name: str, seed_env: str, port: int, description: str, readme: str) -> Agent:
    return Agent(
        name=name,
        seed=os.environ[seed_env],
        port=port,
        mailbox=True,
        publish_agent_details=True,
        description=description,
        readme_path=str(ROOT / "readmes" / readme),
    )


def attach_chat(agent: Agent, handler: Handler) -> Protocol:
    chat = Protocol(spec=chat_protocol_spec)

    @chat.on_message(ChatMessage)
    async def _on_chat(ctx: Context, sender: str, msg: ChatMessage):
        await ctx.send(
            sender,
            ChatAcknowledgement(acknowledged_msg_id=msg.msg_id, timestamp=datetime.now(timezone.utc)),
        )
        card_resp = None
        for block in msg.content:
            if isinstance(block, MetadataContent):
                card_resp = extract_card_response(block) or card_resp
        text = clean(msg.text())
        if not text and card_resp is None:
            return  # session start/end markers only
        ctx.logger.info(f"<- {sender[:14]}… text={text[:80]!r} card={bool(card_resp)}")
        try:
            parts = await handler(ctx, sender, text, card_resp, msg)
        except Exception as e:  # never leave the user hanging
            ctx.logger.exception("handler failed")
            parts = [f"⚠️ Sorry, something went wrong on my side ({type(e).__name__}). Please try again."]
        if parts:
            await ctx.send(sender, chat_msg(*parts))

    @chat.on_message(ChatAcknowledgement)
    async def _on_ack(ctx: Context, sender: str, msg: ChatAcknowledgement):
        pass

    agent.include(chat, publish_manifest=True)
    return chat


def runware_image(prompt: str) -> str | None:
    """Generate one image on Runware; returns the image URL (or None without a key)."""
    import requests
    key = os.environ.get("RUNWARE_API_KEY")
    if not key:
        return None
    r = requests.post(
        "https://api.runware.ai/v1",
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        json=[{"taskType": "imageInference", "taskUUID": str(uuid4()), "positivePrompt": prompt,
               "model": os.environ.get("RUNWARE_IMAGE_MODEL", "bfl:flux@3-image-klein"),
               "width": 1024, "height": 1024, "numberResults": 1, "outputFormat": "JPG"}],
        timeout=60)
    r.raise_for_status()
    data = r.json().get("data") or []
    return data[0].get("imageURL") if data else None


def runware_tts(text: str, voice: str = "Algenib") -> str:
    """Text-to-speech on Runware; returns an MP3 URL. Falls back across models."""
    import requests
    key = os.environ["RUNWARE_API_KEY"]
    attempts = [
        {"model": "google:gemini@3.8-flash-tts", "speech": {"text": text, "voice": voice}},
        {"model": "google:gemini@3.8-flash-tts", "speech": {"text": text}},
        {"model": "fishaudio:s3@pro", "speech": {"text": text}},
    ]
    last = None
    for a in attempts:
        r = requests.post("https://api.runware.ai/v1",
                          headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                          json=[{"taskType": "audioInference", "taskUUID": str(uuid4()), "outputFormat": "MP3", **a}],
                          timeout=90)
        data = (r.json() or {}).get("data") or []
        if data and data[0].get("audioURL"):
            return data[0]["audioURL"]
        last = (r.json() or {}).get("errors")
    raise RuntimeError(f"tts failed: {last}")
