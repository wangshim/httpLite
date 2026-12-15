# -*- coding: utf-8 -*-
"""请求代码生成：cURL / Python / JavaScript。"""
from __future__ import annotations
import json
import re
from urllib.parse import quote
from httplite.constants import METHODS
from httplite.auth import apply_auth, default_auth, set_header
from httplite.utils import substitute, _enabled_pairs, _js_str, _pretty_py_dict, _quote_py, _quote_shell
def _join_query(url: str, query_s: str) -> str:
    """把查询串拼到 URL 上：已带 ? 用 &，末尾 ?/& 或空查询直接用 ?，片段 # 保持在末尾。"""
    if not query_s:
        return url
    base, hash_mark, frag = url.partition("#")
    if "?" not in base:
        sep = "?"
    elif base.endswith(("?", "&")):
        sep = ""
    else:
        sep = "&"
    out = base + sep + query_s
    if hash_mark:
        out += "#" + frag
    return out


def _has_header(headers: dict, name: str) -> bool:
    return any(k.lower() == name.lower() for k in headers)


def generate_code_snippets(req: dict, variables: dict = None) -> dict:
    """把请求快照（snapshot 结构）转成 curl / Python(requests) / JavaScript(fetch) 三段代码。

    认证头由 apply_auth 以预览模式注入（OAuth 2.0 仅使用已缓存 token，不触发网络请求）。
    """
    variables = variables or {}
    method = (req.get("method") or "GET").upper()
    raw_url = substitute(str(req.get("url") or ""), variables).strip()
    auth = req.get("auth") or default_auth()

    params = _enabled_pairs(req.get("params"))
    headers = {}
    for k, v in _enabled_pairs(req.get("headers")):
        set_header(headers, str(k), str(v))
    probe = {
        "method": method,
        "url": raw_url,
        "headers": headers,
        "params": list(params),
        "data": None,
        "files": None,
        "json": None,
        "requests_auth": None,
        "_preview": True,
    }
    try:
        apply_auth(probe, auth, variables)
    except Exception as e:  # noqa: BLE001
        headers["X-HttpLite-Auth-Error"] = str(e)
    params = probe["params"] or []

    query_s = "&".join(f"{quote(k, safe='')}={quote(str(v), safe='')}" for k, v in params)
    url = _join_query(raw_url, query_s)

    body_kind = req.get("body_type") or "none"
    body_json = req.get("body_json") or ""
    body_form = _enabled_pairs(req.get("body_form"))
    body_urlenc = _enabled_pairs(req.get("body_urlenc"))

    # 请求体为 JSON 且用户未手动设置 Content-Type 时自动补齐（curl 不加会按表单提交）
    if body_kind == "JSON" and body_json.strip() and not _has_header(headers, "Content-Type"):
        headers["Content-Type"] = "application/json"

    body_text = ""
    py_body = ""
    body_kw = "data"
    js_pre = []
    js_body_prop = ""

    if body_kind == "JSON" and body_json.strip():
        try:
            obj = json.loads(body_json)
            body_text = json.dumps(obj, ensure_ascii=False)
            py_body = repr(obj)
            body_kw = "json"
        except Exception:
            body_text = body_json
            py_body = repr(body_json)
            body_kw = "data"
        js_body_prop = "  body: " + _js_str(body_text) + ","
    elif body_kind == "form-data" and body_form:
        parts = []
        for k, v in body_form:
            parts.append("-F " + _quote_shell(f"{k}={v}"))
        body_text = " \\\n  ".join(parts)
        py_body = repr({k: ("", str(v)) for k, v in body_form})
        body_kw = "files"
        js_pre.append("const body = new FormData();")
        for k, v in body_form:
            js_pre.append(f"body.append({_js_str(k)}, {_js_str(v)});")
        js_body_prop = "  body,"
    elif body_kind == "x-www-form-urlencoded" and body_urlenc:
        parts = []
        for k, v in body_urlenc:
            parts.append("--data-urlencode " + _quote_shell(f"{k}={v}"))
        body_text = " \\\n  ".join(parts)
        py_body = repr(dict(body_urlenc))
        body_kw = "data"
        js_pre.append(
            "const body = new URLSearchParams("
            + json.dumps(dict(body_urlenc), ensure_ascii=False)
            + ");"
        )
        js_body_prop = "  body,"

    # curl
    if method == "HEAD":
        lines = ["curl -I " + _quote_shell(url)]
    elif method == "GET" and not body_text:
        lines = ["curl " + _quote_shell(url)]
    else:
        lines = [f"curl -X {method} " + _quote_shell(url)]
    lines.append("  --location")
    for k, v in headers.items():
        lines.append(f"  -H {_quote_shell(f'{k}: {v}')}")
    if body_text:
        if body_kind == "form-data":
            lines.append("  " + body_text)
        elif body_kind == "x-www-form-urlencoded":
            lines.append("  " + body_text)
        else:
            lines.append("  --data-raw " + _quote_shell(body_text))
    curl_code = " \\\n".join(lines) + "\n"

    # Python
    py_lines = [
        "import requests",
        "",
        f"url = {_quote_py(url)}",
        "headers = " + _pretty_py_dict(headers) if headers else "headers = {}",
    ]
    if params:
        py_lines.append("params = " + repr(dict(params)))
    if py_body:
        py_lines.append("payload = " + py_body)
    py_lines.append("")
    py_lines.append('resp = requests.request(')
    py_lines.append(f"    {_quote_py(method)}, url,")
    py_lines.append("    headers=headers,")
    if params:
        py_lines.append("    params=params,")
    if py_body:
        py_lines.append(f"    {body_kw}=payload,")
    py_lines.append("    timeout=30,")
    py_lines.append(")")
    py_lines.append("print(resp.status_code)")
    py_lines.append("print(resp.text)")
    py_code = "\n".join(py_lines) + "\n"

    # JavaScript
    js_lines = [f"const url = {_js_str(url)};"]
    js_lines.extend(js_pre)
    js_lines.append("const options = {")
    js_lines.append(f"  method: {_js_str(method)},")
    if headers:
        js_lines.append("  headers: " + json.dumps(headers, ensure_ascii=False, indent=2).replace("\n", "\n  ") + ",")
    else:
        js_lines.append("  headers: {},")
    if js_body_prop:
        js_lines.append(js_body_prop)
    js_lines.append("};")
    if params:
        js_lines.append("const params = " + json.dumps(dict(params), ensure_ascii=False) + ";")
        js_lines.append("options.url = url + '?' + new URLSearchParams(params).toString();")
        js_lines.append("const resp = await fetch(options.url, options);")
    else:
        js_lines.append("const resp = await fetch(url, options);")
    js_lines.append("const data = await resp.json().catch(() => null);")
    js_lines.append("console.log(resp.status, data);")
    js_code = "\n".join(js_lines) + "\n"

    return {"curl": curl_code, "python": py_code, "javascript": js_code}
