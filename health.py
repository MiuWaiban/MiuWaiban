#!/usr/bin/env python3
"""仓库健康周报：统计账号全部公开仓库近 7 天 Actions 成功率、星数与大小变化，生成周报并刷新主页健康行。"""
import json, os, re, urllib.request
from datetime import datetime, timedelta, timezone

CST = timezone(timedelta(hours=8))
TOKEN = os.environ.get("GITHUB_TOKEN", "")

def api(path):
    req = urllib.request.Request("https://api.github.com" + path, headers={
        "User-Agent": "miuwaiban-health/1.0", "Accept": "application/vnd.github+json",
        **({"Authorization": f"Bearer {TOKEN}"} if TOKEN else {})})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode())
    except Exception:
        return None

def fmt_size(kb):
    if kb >= 1024:
        return f"{kb/1024:.1f} MB"
    return f"{kb} KB"

def main():
    now_utc = datetime.now(timezone.utc)
    today = datetime.now(CST).date()
    since = now_utc - timedelta(days=7)

    repos = api("/users/MiuWaiban/repos?per_page=100") or []
    repos = [r for r in repos if not r.get("private")]
    repos.sort(key=lambda r: r["name"].lower())

    prev = {}
    if os.path.exists("health/state.json"):
        try:
            prev = json.load(open("health/state.json", encoding="utf-8")).get("repos", {})
        except Exception:
            prev = {}

    rows, anomalies = [], []
    total_runs = total_success = 0
    state = {}
    for repo in repos:
        name = repo["name"]
        runs_data = api(f"/repos/MiuWaiban/{name}/actions/runs?per_page=100") or {}
        runs = []
        for run in runs_data.get("workflow_runs", []):
            created = datetime.fromisoformat(run["created_at"].replace("Z", "+00:00"))
            if created >= since and run.get("status") == "completed" and run.get("conclusion") in ("success", "failure"):
                runs.append(run)
        runs.sort(key=lambda x: x["created_at"], reverse=True)
        n = len(runs)
        ok = sum(1 for x in runs if x.get("conclusion") == "success")
        rate = (ok / n * 100) if n else None
        total_runs += n
        total_success += ok
        size_kb = repo.get("size", 0)
        stars = repo.get("stargazers_count", 0)
        state[name] = {"size_kb": size_kb, "stars": stars}
        delta = size_kb - prev.get(name, {}).get("size_kb", size_kb)
        delta_s = "—" if name not in prev else (f"+{fmt_size(delta)}" if delta > 0 else (f"-{fmt_size(-delta)}" if delta < 0 else "无变化"))
        rate_s = f"{rate:.0f}%" if rate is not None else "无运行"
        rows.append((name, n, rate_s, stars, fmt_size(size_kb), delta_s))
        # 异常判定
        lead_fail = 0
        for x in runs:
            if x.get("conclusion") == "failure":
                lead_fail += 1
            else:
                break
        if n and rate < 100:
            anomalies.append(f"{name}：近 7 天成功率 {rate_s}（{ok}/{n}）")
        if lead_fail >= 2:
            anomalies.append(f"{name}：最近已连续失败 {lead_fail} 次")

    overall = (total_success / total_runs * 100) if total_runs else 100.0
    lines = [
        f"# 仓库健康周报 · {today.isoformat()}",
        "",
        f"统计范围：账号全部 {len(repos)} 个公开仓库，近 7 天（{since.date().isoformat()} 起）Actions 运行。",
        f"总体成功率 **{overall:.0f}%**（{total_success}/{total_runs} 次）。",
        "",
        "| 仓库 | 近7天运行 | 成功率 | 星数 | 大小 | 大小变化（较上周） |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for name, n, rate_s, stars, size_s, delta_s in rows:
        lines.append(f"| [{name}](https://github.com/MiuWaiban/{name}) | {n} | {rate_s} | {stars} | {size_s} | {delta_s} |")
    lines += ["", "## 异常项", ""]
    if anomalies:
        lines += [f"- ⚠️ {a}" for a in anomalies]
    else:
        lines.append("- 无异常：近 7 天全部运行成功。")
    lines += ["", "---", "", "造物工坊自动生成 · 每周一 09:37 更新"]

    os.makedirs("health", exist_ok=True)
    report_rel = f"health/{today.isoformat()}.md"
    open(report_rel, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    json.dump({"date": today.isoformat(), "repos": state}, open("health/state.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    summary = (f"🩺 仓库健康：{len(repos)} 个仓库近 7 天运行 {total_runs} 次，成功率 {overall:.0f}%"
               + (f"，异常 {len(anomalies)} 项" if anomalies else "，无异常")
               + f" · [周报 {today.isoformat()}]({report_rel})")
    block = f"<!-- HEALTH:START -->\n{summary}\n<!-- HEALTH:END -->"
    readme = open("README.md", encoding="utf-8").read()
    if "<!-- HEALTH:START -->" in readme:
        readme = re.sub(r"<!-- HEALTH:START -->.*?<!-- HEALTH:END -->", block, readme, flags=re.S)
    elif "<!-- TODAY:END -->" in readme:
        readme = readme.replace("<!-- TODAY:END -->", "<!-- TODAY:END -->\n\n" + block, 1)
    else:
        readme = readme.replace("\n", "\n\n" + block + "\n", 1)
    open("README.md", "w", encoding="utf-8").write(readme)
    print(f"health {today}: repos={len(repos)} runs={total_runs} overall={overall:.0f}% anomalies={len(anomalies)}")

if __name__ == "__main__":
    main()
