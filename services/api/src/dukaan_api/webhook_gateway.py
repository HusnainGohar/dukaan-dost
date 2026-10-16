import logging
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, build_opener
from urllib.request import Request as UpstreamRequest

from fastapi import FastAPI, Request, Response
from starlette.concurrency import run_in_threadpool

from dukaan_api.delivery import NoRedirect

logger = logging.getLogger("dukaan_api.webhook_gateway")
PATH = "/webhooks/whatsapp"
MAX_BODY = 1048576
MAX_QUERY = 8192
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, redirect_slashes=False)
opener = build_opener(ProxyHandler({}), NoRedirect())


def forward(method: str, query: str, body: bytes, headers: dict[str, str]) -> Response:
    url = "http://127.0.0.1:8000" + PATH + ("?" + query if query else "")
    request = UpstreamRequest(
        url, data=body if method == "POST" else None, headers=headers, method=method
    )
    try:
        try:
            upstream = opener.open(request, timeout=15)
        except HTTPError as error:
            upstream = error
        with upstream:
            content = upstream.read(MAX_BODY + 1)
            if len(content) > MAX_BODY or 300 <= upstream.code < 400:
                logger.error("gateway_upstream_invalid status=%s", upstream.code)
                return Response(status_code=502)
            response_headers = {"Cache-Control": "no-store"}
            if content_type := upstream.headers.get("Content-Type"):
                response_headers["Content-Type"] = content_type
            return Response(content, status_code=upstream.code, headers=response_headers)
    except (URLError, TimeoutError, OSError):
        logger.error("gateway_upstream_unavailable")
        return Response(status_code=502)


@app.api_route(PATH, methods=["GET", "POST"])
async def webhook(request: Request) -> Response:
    if request.scope["raw_path"] != PATH.encode():
        return Response(status_code=404)
    query = request.scope["query_string"]
    if len(query) > MAX_QUERY:
        logger.warning("gateway_query_too_large")
        return Response(status_code=414)
    try:
        query_text = query.decode("ascii")
    except UnicodeDecodeError:
        logger.warning("gateway_query_invalid")
        return Response(status_code=400)
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > MAX_BODY:
            logger.warning("gateway_body_too_large")
            return Response(status_code=413)
        body.extend(chunk)
    headers = {
        key: request.headers[key]
        for key in ("Content-Type", "X-Hub-Signature-256")
        if key in request.headers
    }
    return await run_in_threadpool(forward, request.method, query_text, bytes(body), headers)
