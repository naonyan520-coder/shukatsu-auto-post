"""公開URLにある画像をインスタにカルーセル投稿する（Instagram API with Instagram Login）。

使い方:
    IG_ACCESS_TOKEN=... python generator/publish_instagram.py \
        --caption-from generator/posts/story_me.json URL1 URL2 ...

トークンは環境変数 IG_ACCESS_TOKEN から読む（GitHub Secrets に保存する）。
--dry-run を付けると、投稿せずにアカウント名の確認だけ行う。
"""
import argparse
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

API = "https://graph.instagram.com/" + os.environ.get("IG_API_VERSION", "v23.0")


def call(method, path, **params):
    params["access_token"] = os.environ["IG_ACCESS_TOKEN"]
    data = urllib.parse.urlencode(params).encode()
    url = f"{API}/{path}"
    if method == "GET":
        req = urllib.request.Request(url + "?" + data.decode())
    else:
        req = urllib.request.Request(url, data=data, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="replace")
        raise SystemExit(f"Instagram API エラー {e.code}（{path}）: {body}")


def wait_ready(container_id):
    for _ in range(30):
        st = call("GET", container_id, fields="status_code")["status_code"]
        if st == "FINISHED":
            return
        if st in ("ERROR", "EXPIRED"):
            raise SystemExit(f"メディアの準備に失敗しました: {container_id} {st}")
        time.sleep(5)
    raise SystemExit("メディアの準備が時間内に終わりませんでした")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("urls", nargs="*")
    ap.add_argument("--caption-from", required=True, help="caption を持つ投稿JSON")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    me = call("GET", "me", fields="user_id,username")
    print(f"投稿先アカウント: @{me['username']}")
    if args.dry_run:
        return
    if not 2 <= len(args.urls) <= 10:
        raise SystemExit("カルーセルは画像2〜10枚です")
    caption = json.load(open(args.caption_from, encoding="utf-8"))["caption"]
    uid = me["user_id"]

    children = []
    for u in args.urls:
        c = call("POST", f"{uid}/media", image_url=u, is_carousel_item="true")["id"]
        wait_ready(c)
        children.append(c)
        print("画像を登録:", u)
    parent = call("POST", f"{uid}/media", media_type="CAROUSEL", children=",".join(children), caption=caption)["id"]
    wait_ready(parent)
    post = call("POST", f"{uid}/media_publish", creation_id=parent)
    print("投稿しました: media id", post["id"])


if __name__ == "__main__":
    main()
