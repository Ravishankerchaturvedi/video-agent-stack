import json
import urllib.error
import urllib.request
import uuid

from .config import Config


class BackendError(Exception):
    pass


def _send(url: str, method: str = "GET", data: bytes | None = None,
          headers: dict | None = None, timeout: float = 30.0):
    req = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            ctype = resp.headers.get("Content-Type", "")
            if "application/json" in ctype:
                try:
                    return resp.status, json.loads(raw)
                except json.JSONDecodeError:
                    return resp.status, {"raw": raw}
            return resp.status, {"status": resp.status, "content_type": ctype, "body": raw}
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        try:
            parsed = json.loads(body)
        except json.JSONDecodeError:
            parsed = {"error": body or f"HTTP {exc.code}"}
        return exc.code, parsed
    except Exception as exc:  # connection refused, DNS failure, timeout
        raise BackendError(str(exc)) from exc


class BackendClient:
    def __init__(self, config: Config):
        self.config = config

    def _label(self, backend: str) -> str:
        return "media-gen" if backend == "media_gen" else "smart-clipper"

    def _json_request(self, backend: str, method: str, path: str, body=None) -> dict:
        base = self.config.base_url(backend)
        url = base + "/api/v1" + path
        data = None
        headers = {}
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        try:
            status, payload = _send(url, method, data, headers, self.config.timeout)
        except BackendError as exc:
            return {"ok": False, "backend": backend,
                    "error": f"{self._label(backend)} unreachable ({url}): {exc}"}
        if status >= 400:
            err = payload.get("error") if isinstance(payload, dict) else None
            return {"ok": False, "backend": backend, "error": err or f"HTTP {status}"}
        return {"ok": True, "backend": backend, "result": payload}

    def _multipart_request(self, backend: str, path: str, field: str,
                           filename: str, content: bytes, mime: str) -> dict:
        base = self.config.base_url(backend)
        url = base + "/api/v1" + path
        boundary = "----video-agent-stack-" + uuid.uuid4().hex
        head = (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="{field}"; filename="{filename}"\r\n'
            f"Content-Type: {mime}\r\n\r\n"
        ).encode("utf-8")
        tail = f"\r\n--{boundary}--\r\n".encode("utf-8")
        body = head + content + tail
        headers = {
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            "Content-Length": str(len(body)),
        }
        try:
            status, payload = _send(url, "POST", body, headers, self.config.timeout)
        except BackendError as exc:
            return {"ok": False, "backend": backend,
                    "error": f"{self._label(backend)} unreachable ({url}): {exc}"}
        if status >= 400:
            err = payload.get("error") if isinstance(payload, dict) else None
            return {"ok": False, "backend": backend, "error": err or f"HTTP {status}"}
        return {"ok": True, "backend": backend, "result": payload}

    def request(self, backends: list[str], method: str, path: str, body=None) -> dict:
        errors = []
        last = None
        for backend in backends:
            res = self._json_request(backend, method, path, body)
            if res["ok"]:
                return res
            last = res
            errors.append(f"{self._label(backend)}: {res.get('error', 'failed')}")
        if last is None:
            return {"ok": False, "error": "no backend configured"}
        if len(errors) == 1:
            return last
        return {"ok": False, "error": "; ".join(errors)}

    def upload(self, backends: list[str], path: str, filename: str,
               content: bytes, mime: str) -> dict:
        errors = []
        last = None
        for backend in backends:
            res = self._multipart_request(backend, path, "file", filename, content, mime)
            if res["ok"]:
                return res
            last = res
            errors.append(f"{self._label(backend)}: {res.get('error', 'failed')}")
        if last is None:
            return {"ok": False, "error": "no backend configured"}
        if len(errors) == 1:
            return last
        return {"ok": False, "error": "; ".join(errors)}

    def health(self, backend: str) -> bool:
        base = self.config.base_url(backend)
        try:
            status, _ = _send(base + "/health", "GET", timeout=self.config.timeout)
        except BackendError:
            return False
        return 200 <= status < 300
