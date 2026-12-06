"""Publikacja przez oficjalne API: Instagram (Instagram API with Instagram Login) i Pinterest (API v5)."""
import json
import os
import time
import urllib.parse
import urllib.request

IG = "https://graph.instagram.com/v22.0"


def _call(method, url, params=None, headers=None, body=None):
    data = None
    if params is not None:
        if method == "GET":
            url += "?" + urllib.parse.urlencode(params)
        else:
            data = urllib.parse.urlencode(params).encode()
    if body is not None:
        data = json.dumps(body).encode()
    req = urllib.request.Request(url, data=data, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"{method} {url.split('?')[0]} -> {e.code}: {e.read().decode()[:500]}")


# ---------------- Instagram ----------------

def _ig(method, path, **params):
    params["access_token"] = os.environ["IG_ACCESS_TOKEN"]
    return _call(method, f"{IG}/{path}", params)


def _wait(container):
    for _ in range(60):
        st = _ig("GET", container, fields="status_code,status").get("status_code")
        if st == "FINISHED":
            return
        if st in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Instagram odrzucił media: {st}")
        time.sleep(10)
    raise RuntimeError("Instagram zbyt długo przetwarza wideo")


def instagram(fmt, urls, caption):
    me = _ig("GET", "me", fields="user_id,username")
    uid = me["user_id"]
    if fmt == "reel":
        c = _ig("POST", f"{uid}/media", media_type="REELS", video_url=urls["video"], cover_url=urls["thumb"], caption=caption, share_to_feed="true")["id"]
    elif fmt == "carousel":
        kids = [_ig("POST", f"{uid}/media", image_url=u, is_carousel_item="true")["id"] for u in urls["images"]]
        for k in kids:
            _wait(k)
        c = _ig("POST", f"{uid}/media", media_type="CAROUSEL", children=",".join(kids), caption=caption)["id"]
    else:
        c = _ig("POST", f"{uid}/media", image_url=urls["images"][0], caption=caption)["id"]
    _wait(c)
    post = _ig("POST", f"{uid}/media_publish", creation_id=c)
    print(f"Instagram @{me.get('username')}: opublikowano {post.get('id')}")
    return post.get("id")


def refresh_instagram_token():
    """Przedłuża token o 60 dni. Zwraca nowy token (zapisywany do sekretów przez workflow, jeśli jest GH_PAT)."""
    r = _call("GET", "https://graph.instagram.com/refresh_access_token",
              {"grant_type": "ig_refresh_token", "access_token": os.environ["IG_ACCESS_TOKEN"]})
    return r["access_token"]


# ---------------- Pinterest ----------------

def pinterest(ebook_id, image_url, title, description, link):
    token = os.environ.get("PINTEREST_TOKEN")
    boards = json.loads(os.environ.get("PINTEREST_BOARDS") or "{}")
    board = boards.get(ebook_id) or boards.get("default")
    if not token or not board:
        print("Pinterest pominięty (brak PINTEREST_TOKEN albo PINTEREST_BOARDS)")
        return None
    body = {"board_id": board, "title": title[:100], "description": description[:500], "link": link,
            "media_source": {"source_type": "image_url", "url": image_url}}
    r = _call("POST", "https://api.pinterest.com/v5/pins", body=body,
              headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    print("Pinterest: opublikowano pin", r.get("id"))
    return r.get("id")


# ---------------- Facebook (strona firmowa) ----------------
FB = "https://graph.facebook.com/v22.0"


def _fb(path, **params):
    params["access_token"] = os.environ["FB_PAGE_TOKEN"]
    return _call("POST", f"{FB}/{path}", params)


def facebook(fmt, urls, caption):
    page = os.environ["FB_PAGE_ID"]
    if fmt == "reel":
        r = _fb(f"{page}/videos", file_url=urls["video"], description=caption)
    elif fmt == "carousel":
        ids = [_fb(f"{page}/photos", url=u, published="false")["id"] for u in urls["images"]]
        params = {"message": caption}
        for i, pid in enumerate(ids):
            params[f"attached_media[{i}]"] = json.dumps({"media_fbid": pid})
        r = _fb(f"{page}/feed", **params)
    else:
        r = _fb(f"{page}/photos", url=urls["images"][0], message=caption)
    print("Facebook: opublikowano", r.get("post_id") or r.get("id"))
    return r.get("post_id") or r.get("id")
