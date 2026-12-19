"""公開URLにある画像（カルーセル）や動画（リール）をインスタに投稿する。

使い方:
    IG_ACCESS_TOKEN=... python generator/publish_instagram.py \
        --caption-from generator/posts/story_me.json URL1 URL2 ...
    IG_ACCESS_TOKEN=... python generator/publish_instagram.py \
        --caption-file caption.txt --reel VIDEO_URL [--cover COVER_URL]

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

VER = os.environ.get("IG_API_VERSION", "v23.0")
# 統合ログイン（システムユーザーのトークン）は graph.facebook.com、
# Instagramログインのトークンは graph.instagram.com を使う
HOSTS = {"facebook": f"https://graph.facebook.com/{VER}", "instagram": f"https://graph.instagram.com/{VER}"}
API = HOSTS["facebook"]


def call(method, path, _quiet=False, **params):
    params["access_token"] = os.environ["IG_ACCESS_TOKEN"]
    data = urllib.parse.urlencode(params).encode()
    url = f"{API}/{path}"
    if method in ("GET", "DELETE"):
        req = urllib.request.Request(url + "?" + data.decode(), method=method)
    else:
        req = urllib.request.Request(url, data=data, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="replace")
        if _quiet:
            print(f"（{API.split('/')[2]} では使えませんでした: {body}）")
            return None
        raise SystemExit(f"Instagram API エラー {e.code}（{path}）: {body}")


def wait_ready(container_id, tries=30):
    for _ in range(tries):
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
    ap.add_argument("--caption-from", help="caption を持つ投稿JSON")
    ap.add_argument("--caption-file", help="キャプションのテキストファイル")
    ap.add_argument("--reel", help="リールにする動画の公開URL")
    ap.add_argument("--cover", help="リールの表紙画像の公開URL")
    ap.add_argument("--no-feed", action="store_true", help="リールをフィード（プロフィールの一覧）に出さない")
    ap.add_argument("--story", nargs="+", help="ストーリーにする画像の公開URL（書いた順に投稿）")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    global API
    uid = os.environ.get("IG_USER_ID", "")
    me = call("GET", uid, _quiet=True, fields="id,username") if uid else None
    if not me:  # Instagramログインのトークンなら /me で分かる
        API = HOSTS["instagram"]
        me = call("GET", "me", fields="user_id,username")
        uid = me["user_id"]
    print(f"投稿先アカウント: @{me['username']}（{API.split('/')[2]}）")
    if args.dry_run:
        return
    if args.story:
        for u in args.story:
            c = call("POST", f"{uid}/media", media_type="STORIES", image_url=u)["id"]
            wait_ready(c)
            post = call("POST", f"{uid}/media_publish", creation_id=c)
            print("ストーリーを投稿しました:", u, "media id", post["id"])
        return
    if args.caption_file:
        caption = open(args.caption_file, encoding="utf-8").read()
    else:
        caption = json.load(open(args.caption_from, encoding="utf-8"))["caption"]

    if args.reel:
        params = dict(media_type="REELS", video_url=args.reel, caption=caption,
                      share_to_feed="false" if args.no_feed else "true")
        if args.cover:
            params["cover_url"] = args.cover
        c = call("POST", f"{uid}/media", **params)["id"]
        wait_ready(c, tries=120)  # 動画の処理は時間がかかる（最大10分）
        post = call("POST", f"{uid}/media_publish", creation_id=c)
        print("リールを投稿しました: media id", post["id"])
        return

    if not 2 <= len(args.urls) <= 10:
        raise SystemExit("カルーセルは画像2〜10枚です")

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
