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


# ---------------- Meta: wspólny token (użytkownik systemowy, nie wygasa) ----------------
GRAPH = "https://graph.facebook.com/v22.0"


def _token():
    return os.environ.get("META_TOKEN") or os.environ.get("IG_ACCESS_TOKEN")


def _g(method, path, **params):
    params.setdefault("access_token", _token())
    return _call(method, f"{GRAPH}/{path}", params)


_page_token = None


def page_token():
    """Token strony pobierany z tokenu użytkownika systemowego."""
    global _page_token
    if not _page_token:
        _page_token = os.environ.get("FB_PAGE_TOKEN") or _g("GET", os.environ["FB_PAGE_ID"], fields="access_token")["access_token"]
    return _page_token


def ig_user_id():
    if os.environ.get("IG_USER_ID"):
        return os.environ["IG_USER_ID"]
    page = os.environ.get("FB_PAGE_ID")
    if page:
        acc = _g("GET", page, fields="instagram_business_account").get("instagram_business_account")
        if acc:
            return acc["id"]
    raise RuntimeError("Nie znam ID konta Instagram: połącz Instagram ze stroną na Facebooku albo ustaw zmienną IG_USER_ID")


def _wait(container):
    for _ in range(60):
        st = _g("GET", container, fields="status_code").get("status_code")
        if st in ("FINISHED", "PUBLISHED", None):
            return
        if st in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Instagram odrzucił media: {st}")
        time.sleep(10)
    raise RuntimeError("Instagram zbyt długo przetwarza wideo")


def instagram(fmt, urls, caption):
    uid = ig_user_id()
    if fmt == "reel":
        c = _g("POST", f"{uid}/media", media_type="REELS", video_url=urls["video"], cover_url=urls["thumb"], caption=caption, share_to_feed="true")["id"]
    elif fmt == "carousel":
        kids = [_g("POST", f"{uid}/media", image_url=u, is_carousel_item="true")["id"] for u in urls["images"]]
        for k in kids:
            _wait(k)
        c = _g("POST", f"{uid}/media", media_type="CAROUSEL", children=",".join(kids), caption=caption)["id"]
    else:
        c = _g("POST", f"{uid}/media", image_url=urls["images"][0], caption=caption)["id"]
    _wait(c)
    post = _g("POST", f"{uid}/media_publish", creation_id=c)
    print("Instagram: opublikowano", post.get("id"))
    return post.get("id")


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

def _fb(path, **params):
    params["access_token"] = page_token()
    return _call("POST", f"{GRAPH}/{path}", params)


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


def facebook_link(message, link):
    """Wpis z linkiem (np. do artykułu) na stronie na Facebooku."""
    r = _fb(f"{os.environ['FB_PAGE_ID']}/feed", message=message, link=link)
    print("Facebook: udostępniono artykuł", r.get("id"))
    return r.get("id")


# ---------------- Instagram: odpowiedzi na komentarze ----------------

def instagram_private_reply(comment_id, text):
    """Wiadomość prywatna do autora komentarza (Private Replies – raz na komentarz, do 7 dni po nim)."""
    r = _call("POST", f"{GRAPH}/{os.environ['FB_PAGE_ID']}/messages",
              {"recipient": json.dumps({"comment_id": comment_id}), "message": json.dumps({"text": text}, ensure_ascii=False),
               "access_token": page_token()})
    return r.get("message_id") or r.get("recipient_id")


def instagram_comment_reply(comment_id, text):
    """Publiczna odpowiedź pod komentarzem."""
    return _g("POST", f"{comment_id}/replies", message=text).get("id")


def permissions():
    """Uprawnienia tokenu – do sprawdzenia, czy automat może czytać komentarze i wysyłać wiadomości."""
    t = _token()
    d = _g("GET", "debug_token", input_token=t).get("data", {})
    return sorted(d.get("scopes", []))
