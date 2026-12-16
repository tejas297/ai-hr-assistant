import logging
import os
import time

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_groq import ChatGroq

from app.llm.client import LLMClient
from app.observability import record_llm_call, record_llm_error

logger = logging.getLogger(__name__)

MODEL = "openai/gpt-oss-20b"

SYSTEM_INSTRUCTION = (
    "Answer only with the final user-facing response. "
    "Do not expose internal reasoning, analysis, or think blocks."
)


class GroqClient(LLMClient):
    def __init__(self, model: str = MODEL, max_retries: int = 2):
        api_key = os.getenv("GROQ_API_KEY")

        if not api_key:
            raise ValueError("GROQ_API_KEY is not configured, please do it.")

        self.model = model
        self.chat = ChatGroq(
            model=model,
            temperature=0,
            max_retries=max_retries,
            api_key=api_key,
        )

    @property
    def runnable(self):
        """Expose the LangChain chat model for LCEL chains."""
        return self.chat

    def generate(self, prompt: str) -> str:
        if not prompt.strip():
            raise ValueError("Prompt cannot be empty")

        prompt_size_chars = len(prompt)
        prompt_size_bytes = len(prompt.encode("utf-8"))
        logger.info(
            "LLM input size: chars=%s, bytes=%s, preview=%s",
            prompt_size_chars,
            prompt_size_bytes,
            prompt[:200],
        )

        start = time.perf_counter()

        try:
            message = self.chat.invoke(
                [
                    SystemMessage(content=SYSTEM_INSTRUCTION),
                    HumanMessage(content=prompt),
                ]
            )
            output = message.content
            if not isinstance(output, str):
                output = str(output)

            duration = time.perf_counter() - start
            record_llm_call(
                model=self.model,
                prompt=prompt,
                output=output,
                duration_seconds=duration,
            )
            output_size_chars = len(output or "")
            output_size_bytes = len((output or "").encode("utf-8"))
            logger.info(
                "LLM output size: chars=%s, bytes=%s, preview=%s",
                output_size_chars,
                output_size_bytes,
                (output or "")[:200],
            )
            return output
        except Exception as exc:
            duration = time.perf_counter() - start
            record_llm_error(model=self.model, error=exc, duration_seconds=duration)
            raise
