"""インスタの投稿を消す（IDを指定）。APIで消せない場合はエラー内容を表示する。

使い方: IG_ACCESS_TOKEN=... python generator/delete_media.py MEDIA_ID
"""
import sys

import publish_instagram as pi

mid = sys.argv[1]
r = pi.call("DELETE", mid, _quiet=True)
if r is None:
    pi.API = pi.HOSTS["instagram"]
    r = pi.call("DELETE", mid, _quiet=True)
print("消しました" if r and r.get("success") else f"APIでは消せませんでした: {r}")
