"""Browser agent: research wedding album design references.

Uses the Chrome DevTools Protocol (CDP). Point `browser_cdp_url` in Settings at
a browser started with remote debugging, for example:

    msedge.exe --remote-debugging-port=9222 --user-data-dir=C:\\temp\\edge-cdp

Then the agent drives that browser through CDP. If no endpoint is reachable
the agent returns a clear error; it never pretends to have browsed. It never
uploads, publishes, purchases or shares photos, and it never downloads files.
"""
from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request

from ..config import load_settings

SEARCH_URL = "https://www.bing.com/search?q={q}"

EXTRACT_JS = r"""
(function () {
  var out = [];
  var nodes = document.querySelectorAll('li.b_algo');
  for (var i = 0; i < nodes.length && out.length < 8; i++) {
    var n = nodes[i];
    var a = n.querySelector('h2 a') || n.querySelector('a');
    var p = n.querySelector('.b_caption p') || n.querySelector('p');
    if (a && a.href) {
      out.push({title: (a.innerText || '').trim(), url: a.href, snippet: p ? (p.innerText || '').trim() : ''});
    }
  }
  return JSON.stringify({title: document.title, results: out,
    text: out.length ? '' : (document.body ? document.body.innerText.slice(0, 600) : '')});
})()
"""


class BrowserUnavailable(RuntimeError):
    pass


class CDPBrowser:
    """Very small CDP client for navigation and text extraction."""

    def __init__(self, cdp_url: str, timeout: float = 20.0):
        self.cdp_url = cdp_url.rstrip("/")
        self.timeout = timeout
        self.ws = None
        self._msg_id = 0

    def _http_json(self, path: str):
        with urllib.request.urlopen(self.cdp_url + path, timeout=6) as r:
            return json.loads(r.read().decode("utf-8", "replace"))

    def connect(self):
        try:
            import websocket  # type: ignore
        except Exception as exc:
            raise BrowserUnavailable(
                "The 'websocket-client' package is missing. Install requirements.txt."
            ) from exc
        try:
            info = self._http_json("/json/version")
        except Exception as exc:
            raise BrowserUnavailable(
                f"Could not reach a browser at {self.cdp_url}. Start Edge/Chrome with "
                "--remote-debugging-port=9222 and set the same URL in Settings."
            ) from exc
        ws_url = info.get("webSocketDebuggerUrl")
        if not ws_url:
            raise BrowserUnavailable("Browser did not report a DevTools websocket URL.")
        try:
            self.ws = websocket.create_connection(
                ws_url, timeout=self.timeout, suppress_origin=True
            )
        except Exception as exc:
            raise BrowserUnavailable(f"Could not connect to browser DevTools: {exc}") from exc

    def _send(self, method: str, params: dict | None = None, session: str | None = None) -> dict:
        self._msg_id += 1
        mid = self._msg_id
        msg = {"id": mid, "method": method, "params": params or {}}
        if session:
            msg["sessionId"] = session
        self.ws.send(json.dumps(msg))
        deadline = time.time() + self.timeout
        while time.time() < deadline:
            raw = self.ws.recv()
            if not raw:
                continue
            try:
                data = json.loads(raw)
            except Exception:
                continue
            if data.get("id") == mid:
                if "error" in data:
                    raise BrowserUnavailable(f"CDP error in {method}: {data['error'].get('message', data['error'])}")
                return data.get("result", {})
        raise BrowserUnavailable(f"Timed out waiting for browser reply to {method}.")

    def close(self):
        try:
            if self.ws is not None:
                self.ws.close()
        except Exception:
            pass
        self.ws = None


def _navigate_and_extract(browser: CDPBrowser, url: str) -> dict:
    target = browser._send("Target.createTarget", {"url": "about:blank"})
    target_id = target["targetId"]
    session = browser._send("Target.attachToTarget", {"targetId": target_id, "flatten": True})["sessionId"]
    try:
        browser._send("Page.enable", {}, session)
        browser._send("Page.navigate", {"url": url}, session)
        result = {"title": "", "url": url, "results": [], "text": ""}
        for _ in range(24):
            time.sleep(0.6)
            try:
                r = browser._send("Runtime.evaluate", {
                    "expression": "document.readyState + '|' + location.href", "returnByValue": True,
                }, session)
                val = str(r.get("result", {}).get("value", ""))
                if val.startswith("complete|") and "bing.com" not in val.split("|", 1)[1][:40] or val.startswith("complete|"):
                    if "bing.com/search" in val or "www.bing.com" in val:
                        time.sleep(1.2)
                    break
            except BrowserUnavailable:
                continue
        r = browser._send("Runtime.evaluate", {
            "expression": EXTRACT_JS, "returnByValue": True,
        }, session)
        raw = r.get("result", {}).get("value")
        if raw:
            try:
                data = json.loads(raw)
                result.update({
                    "title": data.get("title", ""),
                    "results": data.get("results", []),
                    "text": data.get("text", "")[:600],
                })
            except Exception:
                pass
        return result
    finally:
        try:
            browser._send("Target.closeTarget", {"targetId": target_id})
        except Exception:
            pass


def cdp_status(cdp_url: str | None = None) -> dict:
    url = (cdp_url if cdp_url is not None else load_settings().get("browser_cdp_url", "")).strip()
    if not url:
        return {"connected": False, "url": "", "note": "No CDP URL configured. Set it in Settings."}
    try:
        b = CDPBrowser(url, timeout=8)
        b.connect()
        try:
            info = b._http_json("/json/version")
            return {"connected": True, "url": url, "browser": info.get("Browser", ""), "note": "Connected."}
        finally:
            b.close()
    except BrowserUnavailable as exc:
        return {"connected": False, "url": url, "note": str(exc)}


def research(query: str, cdp_url: str | None = None, timeout: float = 25.0) -> dict:
    """Search the web for design references and return titles, links and snippets."""
    query = (query or "").strip()
    if not query:
        raise ValueError("Give a research query first.")
    url = (cdp_url if cdp_url is not None else load_settings().get("browser_cdp_url", "")).strip()
    if not url:
        raise BrowserUnavailable(
            "Browser agent is not connected. Start Edge/Chrome with remote debugging "
            "(--remote-debugging-port=9222) and set the CDP URL in Settings."
        )
    browser = CDPBrowser(url, timeout=timeout)
    browser.connect()
    try:
        full = SEARCH_URL.format(q=urllib.parse.quote_plus(f"{query} wedding album design ideas"))
        return _navigate_and_extract(browser, full)
    finally:
        browser.close()
