"""インスタの数字（フォロワー数・投稿ごとのリーチや保存など）を集めて、レポートにまとめる。

使い方:
    IG_ACCESS_TOKEN=... IG_USER_ID=... python generator/insights.py -o reports/insights
出力: <日付>.json（生データ）と latest.md（読みやすい表）
使えない指標（権限がない・数が少ないなど）は、エラー内容をメモして飛ばす。
"""
import argparse
import datetime as dt
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

VER = os.environ.get("IG_API_VERSION", "v23.0")
# 統合ログイン（Facebook）のトークンは graph.facebook.com、Instagramログインのトークンは graph.instagram.com
HOSTS = [f"https://graph.facebook.com/{VER}", f"https://graph.instagram.com/{VER}"]
API = HOSTS[0]
MEDIA_METRICS = ["reach", "views", "saved", "shares", "likes", "comments", "total_interactions",
                 "profile_visits", "follows", "ig_reels_avg_watch_time"]
ACCOUNT_METRICS = ["reach", "views", "profile_links_taps", "accounts_engaged", "follows_and_unfollows",
                   "total_interactions"]


def get(path, **params):
    params["access_token"] = os.environ["IG_ACCESS_TOKEN"]
    url = f"{API}/{path}?{urllib.parse.urlencode(params)}"
    try:
        with urllib.request.urlopen(url, timeout=60) as r:
            return json.load(r), None
    except urllib.error.HTTPError as e:
        try:
            err = json.loads(e.read().decode())["error"]["message"]
        except Exception:
            err = f"HTTP {e.code}"
        return None, err


def value(item):
    if "total_value" in item:
        return item["total_value"].get("value")
    vals = item.get("values") or []
    return vals[-1].get("value") if vals else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-o", "--out", required=True)
    args = ap.parse_args()
    uid = os.environ["IG_USER_ID"]
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    now = dt.datetime.now(dt.timezone(dt.timedelta(hours=9)))
    rep = {"at": now.isoformat(timespec="minutes"), "errors": {}}

    global API
    for host in HOSTS:
        API = host
        acc, err = get(uid, fields="username,followers_count,follows_count,media_count")
        if acc:
            break
    rep["api"] = API.split("/")[2]
    rep["account"] = acc or {}
    if err:
        rep["errors"]["account"] = err

    since = int((now - dt.timedelta(days=7)).timestamp())
    rep["week"] = {}
    for m in ACCOUNT_METRICS:
        r, err = get(f"{uid}/insights", metric=m, period="day", metric_type="total_value",
                     since=since, until=int(now.timestamp()))
        if err:
            rep["errors"][f"account:{m}"] = err
            continue
        for item in r.get("data", []):
            tv = item.get("total_value", {})
            rep["week"][m] = tv.get("breakdowns") or tv.get("value")

    media, err = get(f"{uid}/media", fields="id,caption,media_type,media_product_type,timestamp,permalink,like_count,comments_count", limit=50)
    if err:
        rep["errors"]["media"] = err
    rep["media"] = []
    for md in (media or {}).get("data", []):
        row = {k: md.get(k) for k in ("id", "media_type", "media_product_type", "timestamp", "permalink", "like_count", "comments_count")}
        row["title"] = (md.get("caption") or "").split("\n")[0][:40]
        for m in MEDIA_METRICS:
            r, err = get(f"{md['id']}/insights", metric=m)
            if err:
                row.setdefault("unavailable", []).append(m)
                rep["errors"].setdefault(f"media:{m}", err)
                continue
            for item in r.get("data", []):
                row[m] = value(item)
        rep["media"].append(row)

    stories, err = get(f"{uid}/stories", fields="id,timestamp")
    rep["stories_live"] = len((stories or {}).get("data", []))

    day = now.strftime("%Y-%m-%d")
    (out / f"{day}.json").write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")

    a = rep["account"]
    lines = [f"# インスタの数字（{rep['at']} 時点）", "",
             f"- @{a.get('username')}：フォロワー **{a.get('followers_count')}** / フォロー中 {a.get('follows_count')} / 投稿 {a.get('media_count')}",
             f"- 直近7日：{json.dumps(rep['week'], ensure_ascii=False)}",
             f"- 今出ているストーリー：{rep['stories_live']}件", "",
             "| 日時 | 種類 | タイトル | リーチ | 閲覧 | 保存 | シェア | いいね | コメント | プロフ訪問 | フォロー |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rep["media"]:
        lines.append("| {} | {} | {} | {} | {} | {} | {} | {} | {} | {} | {} |".format(
            (r["timestamp"] or "")[:16], r.get("media_product_type"), r["title"].replace("|", "／"),
            r.get("reach", "-"), r.get("views", "-"), r.get("saved", "-"), r.get("shares", "-"),
            r.get("like_count", "-"), r.get("comments_count", "-"), r.get("profile_visits", "-"), r.get("follows", "-")))
    if rep["errors"]:
        lines += ["", "## 取れなかった数字", ""] + [f"- {k}: {v}" for k, v in rep["errors"].items()]
    (out / "latest.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
