#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""六级每日十词：在 GitHub Actions 上跑，每天把 10 个六级高频、易混淆的词发到邮箱。

环境变量：
  SMTP_USER   发件邮箱（QQ 邮箱地址）
  SMTP_AUTH   QQ 邮箱 SMTP 授权码（不是密码）
  MAIL_TO     收件邮箱，留空则发给 SMTP_USER
  WECOM_KEY   企业微信群机器人 key（填了就走企业微信，忽略 SMTP）
  FORCE_DATE  手动测试用：按指定日期生成，如 2026-12-18
用法：python3 send.py [--dry]
"""

import json
import os
import smtplib
import ssl
import sys
import urllib.request
from datetime import date, datetime, timedelta, timezone
from email.header import Header
from email.mime.text import MIMEText

TZ = timezone(timedelta(hours=8))
HERE = os.path.dirname(os.path.abspath(__file__))
WORDS_FILE = os.path.join(HERE, "words.json")
EPOCH = date(2026, 12, 18)   # 第 1 组的起始日
BATCH = 10


def load_words():
    with open(WORDS_FILE, encoding="utf-8") as f:
        return json.load(f)


def pick_batch(words, day):
    """按天轮转取 10 个，走完一轮再从头循环。"""
    n = len(words)
    idx = (day - EPOCH).days
    start = (idx * BATCH) % n
    return [words[(start + i) % n] for i in range(BATCH)]


def compose(words, today):
    batch = pick_batch(words, today)
    idx = (today - EPOCH).days
    lines = ["六级每日十词 · %s（第 %d 组）" % (today.strftime("%Y-%m-%d"), idx + 1), ""]
    for i, w in enumerate(batch, 1):
        lines.append("%d. %s  %s  %s  %s" % (i, w["w"], w.get("ipa", ""), w.get("pos", ""), w["zh"]))
        if w.get("eg"):
            lines.append("   " + w["eg"])
        if w.get("ezh"):
            lines.append("   " + w["ezh"])
        if w.get("conf"):
            lines.append("   " + w["conf"])
        lines.append("")
    groups = (len(words) + BATCH - 1) // BATCH
    lines.append("—— 词库共 %d 词，本套第 %d / %d 组" % (len(words), (idx % groups) + 1, groups))
    title = "六级十词 · %s" % today.strftime("%m-%d")
    return title, "\n".join(lines)


def send_smtp(title, body):
    user = os.environ["SMTP_USER"].strip()
    auth = os.environ["SMTP_AUTH"].strip()
    to = (os.environ.get("MAIL_TO") or user).strip()

    msg = MIMEText(body, "plain", "utf-8")
    msg["Subject"] = Header(title, "utf-8")
    msg["From"] = user
    msg["To"] = to

    ctx = ssl.create_default_context()
    try:
        with smtplib.SMTP_SSL("smtp.qq.com", 465, timeout=25, context=ctx) as s:
            s.login(user, auth)
            s.sendmail(user, [to], msg.as_string())
        print("已发送（SMTP_SSL:465）->", to)
        return
    except Exception as e:
        print("465 失败：%s，改试 587 STARTTLS" % e)

    with smtplib.SMTP("smtp.qq.com", 587, timeout=25) as s:
        s.starttls(context=ctx)
        s.login(user, auth)
        s.sendmail(user, [to], msg.as_string())
    print("已发送（587 STARTTLS）->", to)


def send_wecom(body):
    key = os.environ["WECOM_KEY"].strip()
    url = "https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=" + key
    payload = json.dumps({"msgtype": "text", "text": {"content": body}}).encode("utf-8")
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=25) as r:
        data = json.loads(r.read().decode("utf-8"))
    if data.get("errcode") != 0:
        raise RuntimeError("企业微信返回错误：%s" % data)
    print("已发送（企业微信机器人）")


def main():
    dry = "--dry" in sys.argv
    words = load_words()

    force = (os.environ.get("FORCE_DATE") or "").strip()
    today = date.today() if not force else datetime.strptime(force, "%Y-%m-%d").date()
    if not force:
        today = datetime.now(TZ).date()

    title, body = compose(words, today)
    print("=" * 40)
    print(title)
    print("-" * 40)
    print(body)
    print("=" * 40)

    if dry:
        print("[dry-run] 不算发送")
        return 0

    if os.environ.get("WECOM_KEY", "").strip():
        send_wecom(body)
    elif os.environ.get("SMTP_USER", "").strip():
        send_smtp(title, body)
    else:
        print("没有配置 WECOM_KEY 也没有 SMTP_USER，跳过发送")
    return 0


if __name__ == "__main__":
    sys.exit(main())
