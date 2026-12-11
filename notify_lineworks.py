#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""LINE WORKS の門前仲町botから、西村さん本人だけにメッセージを送る。

定時いいねタスクがエラーで止まったときの通知用。

  python notify_lineworks.py "本文"
  python notify_lineworks.py --title "松村さんのいいねが止まりました" "@Umapro_ryo がWindows側に見つかりませんでした"
  python notify_lineworks.py --check          # 設定が揃っているかだけ見る（送らない）

設定は C:\\Users\\jqyy3\\.claude\\lineworks.json を読む（なければ環境変数）。
秘密鍵を含むのでこのファイルはリポジトリに入れない。

必要な値（LINE WORKS Developer Console → アプリ）:
  botId          : Bot の ID（数字）
  clientId       : アプリの Client ID
  clientSecret   : アプリの Client Secret
  serviceAccount : Service Account（xxxx.serviceaccount@<ドメイン>）
  privateKey     : Service Account の秘密鍵（-----BEGIN PRIVATE KEY----- から全部）
  userId         : 送る相手（西村さん本人）の userId かメールアドレス
"""
import argparse, io, json, os, sys, time
from datetime import datetime, timezone, timedelta

JST = timezone(timedelta(hours=9))
CONF = os.path.join(os.path.expanduser("~"), ".claude", "lineworks.json")
KEYS = ["botId", "clientId", "clientSecret", "serviceAccount", "privateKey", "userId"]
TOKEN_URL = "https://auth.worksmobile.com/oauth2/v2.0/token"
API = "https://www.worksapis.com/v1.0"


def load_conf():
    conf = {}
    if os.path.exists(CONF):
        with io.open(CONF, encoding="utf-8") as f:
            conf = json.load(f)
    for k in KEYS:
        env = os.environ.get("LINEWORKS_" + k.upper())
        if env and not conf.get(k):
            conf[k] = env
    pk = conf.get("privateKeyFile")
    if pk and not conf.get("privateKey") and os.path.exists(pk):
        with io.open(pk, encoding="utf-8") as f:
            conf["privateKey"] = f.read()
    missing = [k for k in KEYS if not conf.get(k)]
    return conf, missing


def get_token(conf):
    import jwt, requests
    now = int(time.time())
    assertion = jwt.encode(
        {"iss": conf["clientId"], "sub": conf["serviceAccount"], "iat": now, "exp": now + 3600},
        conf["privateKey"].replace("\\n", "\n"),
        algorithm="RS256",
    )
    r = requests.post(
        TOKEN_URL,
        data={
            "assertion": assertion,
            "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
            "client_id": conf["clientId"],
            "client_secret": conf["clientSecret"],
            "scope": "bot",
        },
        timeout=30,
    )
    if r.status_code != 200:
        raise RuntimeError("トークン取得に失敗: %s %s" % (r.status_code, r.text[:400]))
    return r.json()["access_token"]


def send(conf, text):
    import requests
    token = get_token(conf)
    url = "%s/bots/%s/users/%s/messages" % (API, conf["botId"], conf["userId"])
    r = requests.post(
        url,
        headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"},
        json={"content": {"type": "text", "text": text}},
        timeout=30,
    )
    if r.status_code not in (200, 201):
        raise RuntimeError("送信に失敗: %s %s" % (r.status_code, r.text[:400]))
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("body", nargs="?", default="", help="本文")
    ap.add_argument("--title", default=None, help="1行目に出す見出し")
    ap.add_argument("--task", default=None, help="止まったタスク名（本文に添える）")
    ap.add_argument("--check", action="store_true", help="設定の有無だけ確認して送らない")
    a = ap.parse_args()

    conf, missing = load_conf()

    if a.check:
        if missing:
            print("設定が足りません:", " ".join(missing))
            print("置き場所:", CONF)
            return 1
        print("設定はそろっています:", CONF)
        return 0

    if not a.body and not a.title:
        print("本文がありません", file=sys.stderr)
        return 2

    if missing:
        # 通知できないこと自体でタスクを失敗させない。足りない設定を言って静かに終わる。
        print("LINE WORKSの設定が足りないので通知を送れません:", " ".join(missing), file=sys.stderr)
        print("置き場所:", CONF, file=sys.stderr)
        return 1

    lines = []
    if a.title:
        lines.append(a.title)
    if a.task:
        lines.append("タスク: " + a.task)
    if a.body:
        lines.append(a.body)
    lines.append(datetime.now(JST).strftime("%Y-%m-%d %H:%M"))
    text = "\n".join(lines)

    try:
        send(conf, text)
    except Exception as e:
        print("通知を送れませんでした:", e, file=sys.stderr)
        return 1
    print("通知を送りました")
    return 0


if __name__ == "__main__":
    sys.exit(main())
