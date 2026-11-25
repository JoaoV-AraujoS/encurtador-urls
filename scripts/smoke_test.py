"""Teste funcional via HTTP. Não segue o redirecionamento para o site externo."""

import argparse
import json
import urllib.error
import urllib.request


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://localhost:8000")
    origin = parser.parse_args().base_url.rstrip("/")
    opener = urllib.request.build_opener(NoRedirect)

    def request(path, method="GET", payload=None):
        body = None if payload is None else json.dumps(payload).encode()
        req = urllib.request.Request(
            origin + path,
            data=body,
            method=method,
            headers={"Content-Type": "application/json", "User-Agent": "shortener-smoke-test"},
        )
        try:
            response = opener.open(req, timeout=10)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            return response.status, response.headers, response.read()

    code = None
    try:
        status, _, _ = request("/health/ready")
        if status != 200:
            raise RuntimeError(f"Prontidão retornou {status}.")
        status, _, body = request(
            "/api/v1/links", "POST", {"original_url": "https://example.com/smoke-test"}
        )
        if status != 201:
            raise RuntimeError(f"Criação retornou {status}.")
        link = json.loads(body)
        code = link["code"]
        status, headers, _ = request(f"/r/{code}")
        if status != 302 or headers.get("Location") != link["original_url"]:
            raise RuntimeError("Redirecionamento incorreto.")
        status, _, body = request(f"/api/v1/links/{code}")
        if status != 200 or json.loads(body)["total_accesses"] != 1:
            raise RuntimeError("Acesso não contabilizado.")
        status, _, _ = request(f"/api/v1/links/{code}/deactivate", "POST")
        if status != 200 or request(f"/r/{code}")[0] != 410:
            raise RuntimeError("Desativação incorreta.")
        print("OK: prontidão, criação, HTTP 302, contagem e desativação.")
    finally:
        if code:
            request(f"/api/v1/links/{code}/deactivate", "POST")


if __name__ == "__main__":
    main()
