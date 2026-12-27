import os
from dataclasses import dataclass

DEFAULT_MEDIA_GEN_URL = "http://127.0.0.1:3201"
DEFAULT_SMART_CLIPPER_URL = "http://127.0.0.1:3202"
DEFAULT_TIMEOUT = 30.0


@dataclass(frozen=True)
class Config:
    media_gen_url: str = DEFAULT_MEDIA_GEN_URL
    smart_clipper_url: str = DEFAULT_SMART_CLIPPER_URL
    timeout: float = DEFAULT_TIMEOUT

    @classmethod
    def from_env(cls) -> "Config":
        timeout_raw = os.environ.get("VIDEO_AGENT_TIMEOUT", str(DEFAULT_TIMEOUT))
        try:
            timeout = float(timeout_raw)
        except ValueError:
            timeout = DEFAULT_TIMEOUT
        return cls(
            media_gen_url=os.environ.get("MEDIA_GEN_URL", DEFAULT_MEDIA_GEN_URL).rstrip("/"),
            smart_clipper_url=os.environ.get("SMART_CLIPPER_URL", DEFAULT_SMART_CLIPPER_URL).rstrip("/"),
            timeout=timeout if timeout > 0 else DEFAULT_TIMEOUT,
        )

    def base_url(self, backend: str) -> str:
        if backend == "media_gen":
            return self.media_gen_url
        if backend == "smart_clipper":
            return self.smart_clipper_url
        raise ValueError(f"unknown backend: {backend}")
