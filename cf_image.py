# cf_image.py - Cloudflare Workers AI image fallback (flux-1-schnell)
import base64
import os
import random

import requests

MODEL = os.getenv("CLOUDFLARE_IMAGE_MODEL", "@cf/black-forest-labs/flux-1-schnell")


def _creds():
    acc = os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip()
    tok = os.getenv("CLOUDFLARE_API_TOKEN", "").strip()
    return acc, tok


def available():
    acc, tok = _creds()
    return bool(acc and tok)


def is_quota_error(msg):
    low = str(msg or "").lower()
    keys = ("429", "resource_exhausted", "limit: 0", "quota", "503", "unavailable", "billing")
    return any(k in low for k in keys)


def generate(prompt, n=1):
    """[(bytes, mime), ...] return garchha. Fail bhaye RuntimeError."""
    acc, tok = _creds()
    url = f"https://api.cloudflare.com/client/v4/accounts/{acc}/ai/run/{MODEL}"
    out = []
    last = ""
    for k in range(max(1, min(int(n), 4))):
        r = requests.post(
            url,
            headers={"Authorization": "Bearer " + tok},
            json={"prompt": str(prompt)[:1900] + (", alternate composition" if k else "")},
            timeout=120,
        )
        try:
            j = r.json()
        except Exception:
            last = "HTTP %s" % r.status_code
            break
        img = (j.get("result") or {}).get("image")
        if r.status_code == 200 and img:
            out.append((base64.b64decode(img), "image/jpeg"))
            continue
        last = "HTTP %s %s" % (r.status_code, str(j.get("errors"))[:200])
        break
    if not out and last:
        raise RuntimeError(last)
    return out