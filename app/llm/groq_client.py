import logging
import os
import time

from groq import Groq

from app.llm.client import LLMClient
from app.observability import record_llm_call, record_llm_error

logger = logging.getLogger(__name__)


class GroqClient(LLMClient):

    def __init__(self):
        api_key = os.getenv("GROQ_API_KEY")

        if not api_key:
            raise ValueError("GROQ_API_KEY is not configured, please do it.")

        self.client = Groq(api_key=api_key)

    def generate(self, prompt: str) -> str:
        if not prompt.strip():
            raise ValueError("Prompt cannot be empty")

        model = "openai/gpt-oss-20b"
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
            response = self.client.chat.completions.create(
                model=model,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "Answer only with the final user-facing response. "
                            "Do not expose internal reasoning, analysis, or think blocks."
                        ),
                    },
                    {
                        "role": "user",
                        "content": prompt,
                    }
                ],
                temperature=0,
            )
            output = response.choices[0].message.content
            duration = time.perf_counter() - start
            record_llm_call(
                model=model,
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
            record_llm_error(model=model, error=exc, duration_seconds=duration)
            raise