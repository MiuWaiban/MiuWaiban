#!/usr/bin/env python3
"""造物工坊年度回顾：汇总全年打卡、探宝、图册、地震、ISS，生成 reviews/<年>.md。"""
import json, os, re, urllib.request
from datetime import datetime, timedelta, timezone

CST = timezone(timedelta(hours=8))
API = "https://api.github.com"
TOKEN = os.environ.get("GITHUB_TOKEN", "")

def api(path):
    req = urllib.request.Request(API + path, headers={
        "User-Agent": "miuwaiban-annual/1.0", "Accept": "application/vnd.github+json",
        **({"Authorization": f"Bearer {TOKEN}"} if TOKEN else {})})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode())
    except Exception:
        return None

def raw(url):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "miuwaiban-annual/1.0"})
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.read().decode("utf-8", "replace")
    except Exception:
        return None

def tree_paths(repo):
    d = api(f"/repos/MiuWaiban/{repo}/git/trees/main?recursive=1")
    if not d: return []
    return [x["path"] for x in d.get("tree", []) if x["type"] == "blob"]

def main():
    now = datetime.now(CST)
    year = now.year
    y = str(year)

    # AutoGreen 全年打卡
    total, best_day, best_n = 0, "-", 0
    per_day = {}
    page = 1
    while page <= 30:
        commits = api(f"/repos/MiuWaiban/AutoGreen/commits?per_page=100&page={page}")
        if not commits: break
        for c in commits:
            msg = c["commit"]["message"]
            date = c["commit"]["author"]["date"][:10]
            if "每日一格" in msg and date.startswith(y):
                per_day[date] = per_day.get(date, 0) + 1
        if len(commits) < 100: break
        page += 1
    total = sum(per_day.values())
    if per_day:
        best_day, best_n = max(per_day.items(), key=lambda kv: kv[1])

    # 探宝全年期数
    entries = [p for p in tree_paths("open-source-daily") if p.startswith(f"entries/{y}-")]
    picks = []
    deployed = []
    for p in sorted(entries):
        text = raw(f"https://raw.githubusercontent.com/MiuWaiban/open-source-daily/main/{p}") or ""
        m = re.search(r"- 仓库：\[([^\]]+)\]", text)
        name = m.group(1) if m else p
        picks.append((p[8:18], name))
        if "已部署" in text.split("## 部署")[-1][:200]:
            deployed.append(name)

    # 图册
    pics = [p for p in tree_paths("daily-picture") if p.startswith("pictures/") and p.endswith(".jpg")]
    arts = [p for p in tree_paths("daily-art") if p.startswith("art/") and p.endswith(".jpg")]
    clouds = [p for p in pics if p.endswith("-cloud.jpg")]

    # 地震
    quake_line = "地震数据更新中"
    csv_text = raw("https://raw.githubusercontent.com/MiuWaiban/earthquake-daily/main/data/quakes.csv")
    if csv_text:
        import csv, io
        rows = [r for r in csv.DictReader(io.StringIO(csv_text)) if r.get("time", "").startswith(y)]
        if rows:
            mags = []
            for r in rows:
                try: mags.append((float(r["magnitude"]), r))
                except Exception: pass
            mags.sort(key=lambda x: -x[0])
            top = mags[0][1]
            quake_line = f"共记录 {len(rows)} 起，最大 M{mags[0][0]:.1f}（{top['time'][:10]}，{top['location']}）"
        else:
            quake_line = "本年暂无记录"

    # ISS 全年可见次数（抽查全部过境页）
    iss_pages = [p for p in tree_paths("iss-over-china") if p.startswith("passes/")]
    visible = 0
    for p in iss_pages:
        text = raw(f"https://raw.githubusercontent.com/MiuWaiban/iss-over-china/main/{p}") or ""
        visible += text.count("✅")

    lines = [
        f"# 造物工坊 · {year} 年度回顾",
        "",
        f"> 生成于 {now:%Y-%m-%d %H:%M}（北京时间）。账号 MiuWaiban 建于 2026-12-16，本回顾统计 {year} 年数据。",
        "",
        "## 🌱 打卡",
        "",
        f"- 全年打卡提交：**{total} 次**",
        f"- 最热闹的一天：{best_day}，{best_n} 格",
        "",
        "## 🔎 每日开源探宝",
        "",
        f"- 全年共 {len(picks)} 期",
    ]
    for d, name in picks[-12:]:
        lines.append(f"- {d}：{name}")
    if len(picks) > 12:
        lines.append(f"- ……更早的 {len(picks)-12} 期见探宝清单仓库")
    lines += [
        f"- 月度部署落地：{len(deployed)} 个" + (f"（{'、'.join(deployed)}）" if deployed else ""),
        "",
        "## 🖼️ 每日图册",
        "",
        f"- 每日一图收录：{len(pics)} 张（含卫星云图 {len(clouds)} 张）",
        f"- 每日程序画：{len(arts)} 幅",
        "",
        "## 🛰️ 天文与地球",
        "",
        f"- 地震速报：{quake_line}",
        f"- ISS 中国过境：全年十城肉眼可见共 {visible} 次",
        "",
        "---",
        "",
        "造物工坊自动生成 · 明年见 🌱",
    ]
    os.makedirs("reviews", exist_ok=True)
    open(f"reviews/{year}.md", "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print(f"annual review {year}: commits={total} picks={len(picks)} pics={len(pics)} arts={len(arts)} iss_visible={visible}")

if __name__ == "__main__":
    main()
