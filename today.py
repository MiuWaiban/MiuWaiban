#!/usr/bin/env python3
"""造物工坊今日状态卡：汇总打卡目标、昨日地震、今日 ISS、今日月相、节气、今日探宝，生成状态卡 SVG 并刷新主页图册。"""
import hashlib, re, urllib.request, urllib.error
from datetime import datetime, timedelta, timezone

CST = timezone(timedelta(hours=8))
RAW = "https://raw.githubusercontent.com/MiuWaiban"

def fetch(url):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "miuwaiban-today/1.0"})
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.read().decode("utf-8", "replace")
    except Exception:
        return None

def exists(url):
    try:
        req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "miuwaiban-today/1.0"})
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status == 200
    except Exception:
        return False

def main():
    now_cst = datetime.now(CST)
    today = now_cst.date()
    yesterday = today - timedelta(days=1)
    utc_date = datetime.now(timezone.utc).date().isoformat()
    target = 8 + int(hashlib.sha256(utc_date.encode()).hexdigest()[:8], 16) % 37

    # 昨日地震
    quake_line = "昨日地震：数据更新中"
    csv_text = fetch(f"{RAW}/earthquake-daily/main/data/quakes.csv")
    if csv_text:
        import csv, io
        rows = [r for r in csv.DictReader(io.StringIO(csv_text)) if r.get("time", "").startswith(yesterday.isoformat())]
        if rows:
            mags = []
            for r in rows:
                try: mags.append(float(r["magnitude"]))
                except Exception: pass
            quake_line = f"昨日地震：{len(rows)} 起" + (f"，最大 M{max(mags):.1f}" if mags else "")
        else:
            quake_line = "昨日地震：无记录（平静的一天）"

    # 今日 ISS 全国可见过境
    iss_line = "今日 ISS：过境表更新中"
    iss_md = fetch(f"{RAW}/iss-over-china/main/passes/{today:%Y}/{today:%m}/{today.isoformat()}.md")
    if iss_md:
        vis_rows = []
        for l in iss_md.splitlines():
            if l.startswith("|") and "✅" in l:
                cells = [c.strip() for c in l.strip().strip("|").split("|")]
                if len(cells) >= 3:
                    try: vis_rows.append((float(cells[2].replace("°", "")), cells[1]))
                    except Exception: pass
        if vis_rows:
            el, tm = max(vis_rows)
            iss_line = f"今日 ISS：中国境内 {len(vis_rows)} 次肉眼可见，最佳 {tm}（{el:.0f}°）"
        else:
            iss_line = "今日 ISS：中国境内无肉眼可见过境"

    # 今日月相（来自 daily-sky 今日页）
    moon_line = "今日月相：更新中"
    sky_md = fetch(f"{RAW}/daily-sky/main/daily/{today:%Y}/{today:%m}/{today.isoformat()}.md")
    if sky_md:
        m_name = re.search(r"- 月相：\*\*([^*]+)\*\*", sky_md)
        m_illum = re.search(r"- 照亮比例：([\d.]+%)", sky_md)
        m_age = re.search(r"- 月龄：([\d.]+) 天", sky_md)
        if m_name and m_illum:
            moon_line = f"今日月相：{m_name.group(1).strip()}，照亮 {m_illum.group(1)}"
            if m_age:
                moon_line += f"（月龄 {m_age.group(1)} 天）"

    # 节气（来自 solar-term README 的今日块）
    solar_line = "节气：更新中"
    solar_md = fetch(f"{RAW}/solar-term/main/README.md")
    if solar_md:
        m_block = re.search(r"<!-- TODAY:START -->(.*?)<!-- TODAY:END -->", solar_md, flags=re.S)
        block = m_block.group(1) if m_block else solar_md
        m_countdown = re.search(r"距([^\s*，。]+)还有\s*(\d+)\s*天(?:（[^）]*）)?，今处([^\s*，。]+)节气", block)
        m_today_term = re.search(r"今日([^\s*，。]+)，\d{2}:\d{2} 交节", block)
        m_festival = re.search(r"今日([^\s*，。]+)；下一节气([^\s*，。]+)在\s*(\d+)\s*天后", block)
        if m_countdown:
            solar_line = f"节气：距{m_countdown.group(1)} {m_countdown.group(2)} 天，今处{m_countdown.group(3)}"
        elif m_today_term:
            solar_line = f"节气：今日{m_today_term.group(1)}交节"
        elif m_festival:
            solar_line = f"节气：今日{m_festival.group(1)}，距{m_festival.group(2)} {m_festival.group(3)} 天"

    # 今日探宝
    pick_line = "今日探宝：09:07 更新"
    entry = fetch(f"{RAW}/open-source-daily/main/entries/{today.isoformat()}.md")
    if entry:
        m = re.search(r"- 仓库：\[([^\]]+)\]", entry)
        if m:
            pick_line = f"今日探宝：{m.group(1).strip()[:44]}"

    lines = [
        f"今日打卡目标：{target} 格（全天自动补齐）",
        quake_line,
        iss_line,
        moon_line,
        solar_line,
        pick_line,
    ]

    def svg(dark):
        bg = "#0d1117" if dark else "#ffffff"
        fg = "#e6edf3" if dark else "#1f2328"
        sub = "#8b949e" if dark else "#656d76"
        accent = "#3fb950" if dark else "#1a7f37"
        rows = "".join(
            f'<text x="28" y="{92 + i*30}" font-size="15" fill="{fg}">{l}</text>' for i, l in enumerate(lines)
        )
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="640" height="288">'
            f'<rect width="640" height="288" rx="12" fill="{bg}" stroke="{sub}" stroke-opacity="0.35"/>'
            f'<rect width="8" height="288" rx="4" fill="{accent}"/>'
            f'<text x="28" y="44" font-size="19" font-weight="bold" fill="{fg}">今日状态 · {today.isoformat()}</text>'
            f'<text x="28" y="68" font-size="12" fill="{sub}">造物工坊每日自动汇总（北京时间 {now_cst:%H:%M} 更新）</text>'
            f"{rows}</svg>"
        )

    import os
    os.makedirs("assets", exist_ok=True)
    open("assets/today.svg", "w", encoding="utf-8").write(svg(False))
    open("assets/today-dark.svg", "w", encoding="utf-8").write(svg(True))

    # 今日图册（今天的还没生成就用昨天的）
    def img_url(kind):
        for d in (today, yesterday):
            if kind == "cloud":
                u = f"{RAW}/daily-picture/main/pictures/{d.isoformat()}-cloud.jpg"
            else:
                u = f"{RAW}/daily-art/main/art/{d:%Y}/{d:%m}/{d.isoformat()}.jpg"
            if exists(u):
                return u, d
        return None, None

    cloud_u, cloud_d = img_url("cloud")
    art_u, art_d = img_url("art")
    imgs = ""
    if cloud_u:
        imgs += f'<img src="{cloud_u}" width="49%" alt="向日葵卫星中国区云图 {cloud_d}"> '
    if art_u:
        imgs += f'<img src="{art_u}" width="49%" alt="每日程序画 {art_d}">'

    block = (
        "<!-- TODAY:START -->\n"
        '<picture><source media="(prefers-color-scheme: dark)" srcset="assets/today-dark.svg">'
        '<img src="assets/today.svg" alt="今日状态卡"></picture>\n\n'
        f"{imgs}\n"
        "<!-- TODAY:END -->"
    )
    readme = open("README.md", encoding="utf-8").read()
    if "<!-- TODAY:START -->" in readme:
        readme = re.sub(r"<!-- TODAY:START -->.*?<!-- TODAY:END -->", block, readme, flags=re.S)
    else:
        anchor = "新项目建好后登记到对应分类。"
        readme = readme.replace(anchor, anchor + "\n\n" + block, 1)
    open("README.md", "w", encoding="utf-8").write(readme)
    print("today card updated:", today.isoformat(), "| target", target)

if __name__ == "__main__":
    main()
