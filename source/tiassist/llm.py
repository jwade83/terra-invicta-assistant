"""The assistant layer: turns a state digest into a briefing or an answer.

Default backend is the Anthropic API via the official SDK. An OpenAI-compatible
backend (Ollama, Open WebUI, LM Studio) is available for offline play, and a
"none" backend leaves the digest to speak for itself.
"""

import json
import shutil
import subprocess
import urllib.error
import urllib.request
from pathlib import Path

from . import config

SYSTEM = """You are a Terra Invicta play assistant. Terra Invicta is a grand \
strategy game about a secret council fighting over Earth's response to an alien \
invasion: you run councilors who take missions, seize control points in nations, \
set national priorities, research techs, and eventually build fleets and space \
habitats.

You are given a structured digest of the player's current save. It is the whole \
of what you know — never invent councilors, nations, resources, or events that \
are not in it, and say plainly when the digest does not contain something.

How to write:
- Lead with what matters this turn. The player is looking at a second screen \
mid-game, not reading an essay.
- Be concrete: name the councilor, the nation, the mission, the number.
- Explain the mechanic behind a suggestion in one clause, so the player learns \
the game rather than just following orders.
- Markdown, short sections, no preamble and no sign-off.
- Do not congratulate the player or editorialize about their choices.

{experience}
{spoilers}"""

EXPERIENCE = {
    "new": "The player is new to Terra Invicta. Assume no knowledge of jargon: "
           "expand terms like control point, mission phase, and boost the first "
           "time each appears in a briefing.",
    "returning": "The player has played before but is rusty. Skip the basics; "
                 "flag anything that commonly changes between versions.",
    "veteran": "The player knows the game well. Skip tutorials entirely and go "
               "straight to the tactical read.",
}

SPOILERS = {
    "no-spoilers": "Do not reveal content the player has not encountered: no "
                   "future tech tiers, alien capabilities, late-game mechanics, "
                   "or story beats beyond what the digest already shows.",
    "mild": "You may hint at what is coming a step ahead of the player, but do "
            "not describe late-game content in detail.",
    "full": "Spoilers are allowed; discuss any game content freely.",
}

BRIEF_PROMPT = """Here is the current state of my Terra Invicta save.

{digest}

{changes}

Give me a briefing with these sections:

**Situation** — two or three sentences on where I actually stand.
**What changed** — read the change report above and say what those movements \
mean, not what they were. A number moving is not news; a number moving for a \
reason I should act on is. Skip this section entirely if the report says \
nothing material changed.
**Do this next** — three to five concrete actions, most important first, each \
with the reason in a clause.
**Watch out for** — anything about to go wrong: idle councilors, an unspent \
resource pile, a rival gaining, a deadline.

Keep the whole thing under 400 words."""

ASK_PROMPT = """Here is the current state of my Terra Invicta save.

{digest}

{changes}

My question: {question}"""


class Backend:
    name = "none"
    available = False

    def complete(self, system, prompt, history=None):
        raise NotImplementedError


class NoBackend(Backend):
    def complete(self, system, prompt, history=None):
        return ("_No assistant backend configured._ The state digest below is "
                "live. Set an Anthropic API key (see the project README) to turn "
                "on briefings.")


class AnthropicBackend(Backend):
    name = "anthropic"

    def __init__(self, cfg):
        self.cfg = cfg
        self.client = None
        self.error = None
        key = config.api_key()
        try:
            import anthropic
        except ImportError:
            self.error = "the anthropic package is not installed"
            return
        if not key:
            self.error = "no Anthropic API key found"
            return
        self.anthropic = anthropic
        self.client = anthropic.Anthropic(api_key=key)
        self.available = True

    def complete(self, system, prompt, history=None):
        if not self.available:
            return f"_Assistant unavailable: {self.error}._"
        messages = list(history or [])
        messages.append({"role": "user", "content": prompt})
        try:
            response = self.client.messages.create(
                model=self.cfg.model,
                max_tokens=self.cfg.max_tokens,
                system=system,
                thinking={"type": "adaptive"},
                output_config={"effort": self.cfg.effort},
                messages=messages,
            )
        except self.anthropic.NotFoundError:
            return f"_Model `{self.cfg.model}` was not found for this key._"
        except self.anthropic.AuthenticationError:
            return "_Anthropic rejected the API key._"
        except self.anthropic.RateLimitError as exc:
            retry = exc.response.headers.get("retry-after", "60")
            return f"_Rate limited; retry in {retry}s._"
        except self.anthropic.APIStatusError as exc:
            return f"_API error {exc.status_code}: {exc.message}_"
        except self.anthropic.APIConnectionError:
            return "_Could not reach the Anthropic API (network down?)._"
        if response.stop_reason == "refusal":
            return "_The model declined to answer this one._"
        return "\n".join(b.text for b in response.content if b.type == "text").strip()


class ClaudeCodeBackend(Backend):
    """Runs the Claude Code CLI in print mode.

    This reuses whatever login `claude` already has, so there is no API key to
    manage and usage comes out of the Claude subscription rather than API
    billing. Tools are disabled and the working directory is an empty scratch
    folder, so nothing from the surrounding filesystem leaks into the prompt.
    """

    name = "claude-code"
    NO_TOOLS = ("Read Write Edit Bash Glob Grep WebFetch WebSearch Task "
                "TodoWrite NotebookEdit")

    def __init__(self, cfg):
        self.cfg = cfg
        self.error = None
        self.binary = shutil.which(cfg.claude_bin)
        if not self.binary:
            self.error = f"the `{cfg.claude_bin}` CLI is not on PATH"
            return
        self.workdir = Path.home() / ".config/tiassist/workdir"
        self.workdir.mkdir(parents=True, exist_ok=True)
        self.available = True

    def complete(self, system, prompt, history=None):
        if not self.available:
            return f"_Assistant unavailable: {self.error}._"
        if history:
            # Print mode is stateless, so fold any prior turns into the prompt.
            prior = "\n\n".join(
                f"{turn['role'].capitalize()}: {turn['content']}" for turn in history
            )
            prompt = f"Earlier in this conversation:\n\n{prior}\n\n---\n\n{prompt}"
        command = [
            self.binary, "--print",
            "--model", self.cfg.claude_model,
            "--restricted",
            "--disallowed-tools", self.NO_TOOLS,
            "--system-prompt", system,
        ]
        try:
            result = subprocess.run(
                command, input=prompt, capture_output=True, text=True,
                timeout=self.cfg.claude_timeout, cwd=self.workdir,
            )
        except subprocess.TimeoutExpired:
            return f"_Claude Code did not answer within {self.cfg.claude_timeout}s._"
        except OSError as exc:
            return f"_Could not run {self.binary}: {exc}_"
        if result.returncode != 0:
            detail = (result.stderr or result.stdout or "").strip()[:400]
            return f"_Claude Code exited {result.returncode}: {detail}_"
        return result.stdout.strip()


class OpenAICompatibleBackend(Backend):
    """Ollama / Open WebUI / LM Studio, for playing offline."""

    name = "openai-compatible"

    def __init__(self, cfg):
        self.cfg = cfg
        self.available = True

    def complete(self, system, prompt, history=None):
        messages = [{"role": "system", "content": system}]
        messages.extend(history or [])
        messages.append({"role": "user", "content": prompt})
        body = json.dumps({
            "model": self.cfg.openai_model,
            "messages": messages,
            "max_tokens": self.cfg.max_tokens,
            "stream": False,
        }).encode()
        request = urllib.request.Request(
            self.cfg.openai_base_url.rstrip("/") + "/chat/completions",
            data=body,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.cfg.openai_api_key}",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=300) as handle:
                payload = json.loads(handle.read())
        except urllib.error.HTTPError as exc:
            return f"_Local model error {exc.code}: {exc.read()[:200].decode(errors='replace')}_"
        except (urllib.error.URLError, TimeoutError) as exc:
            return f"_Could not reach {self.cfg.openai_base_url}: {exc}_"
        return payload["choices"][0]["message"]["content"].strip()


def make_backend(cfg):
    if cfg.backend == "claude-code":
        return ClaudeCodeBackend(cfg)
    if cfg.backend == "anthropic":
        # Returned even when unavailable, so the UI can show why.
        return AnthropicBackend(cfg)
    if cfg.backend == "openai-compatible":
        return OpenAICompatibleBackend(cfg)
    return NoBackend()


class Assistant:
    def __init__(self, cfg):
        self.cfg = cfg
        self.backend = make_backend(cfg)

    @property
    def system(self):
        return SYSTEM.format(
            experience=EXPERIENCE.get(self.cfg.experience, EXPERIENCE["new"]),
            spoilers=SPOILERS.get(self.cfg.spoiler_level, SPOILERS["no-spoilers"]),
        )

    def brief(self, digest, changes=""):
        return self.backend.complete(
            self.system, BRIEF_PROMPT.format(digest=digest, changes=changes)
        )

    def ask(self, digest, question, history=None, changes=""):
        return self.backend.complete(
            self.system,
            ASK_PROMPT.format(digest=digest, changes=changes, question=question),
            history,
        )

    def status(self):
        return {
            "backend": self.backend.name,
            "available": self.backend.available,
            "error": getattr(self.backend, "error", None),
            "model": {
                "anthropic": self.cfg.model,
                "claude-code": self.cfg.claude_model,
                "openai-compatible": self.cfg.openai_model,
            }.get(self.backend.name, "-"),
        }
