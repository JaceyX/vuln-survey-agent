"""NVD / CVE 采集：把论文结论落到具体漏洞上，也用作 CWE 过滤器。

NVD API 2.0，无 key 时限速较严（约 5 次 / 30s），这里做了节流。
"""
from __future__ import annotations

import time

import requests

API = "https://services.nvd.nist.gov/rest/json/cves/2.0"


def _to_cve(item: dict) -> dict:
    cve = item.get("cve", {})
    descs = cve.get("descriptions") or []
    desc = next((d["value"] for d in descs if d.get("lang") == "en"), "")
    cwes = []
    for weakness in cve.get("weaknesses") or []:
        for d in weakness.get("description") or []:
            if d.get("value", "").startswith("CWE-"):
                cwes.append(d["value"])
    metrics = cve.get("metrics") or {}
    score = None
    for key in ("cvssMetricV31", "cvssMetricV30", "cvssMetricV2"):
        if metrics.get(key):
            score = metrics[key][0].get("cvssData", {}).get("baseScore")
            break
    return {
        "paper_id": "cve:" + cve.get("id", ""),
        "cve_id": cve.get("id", ""),
        "title": cve.get("id", ""),
        "abstract": desc,
        "published": cve.get("published", ""),
        "year": int(cve.get("published", "2000")[:4]) if cve.get("published") else None,
        "cwe": sorted(set(cwes)),
        "cvss": score,
        "source": "nvd",
    }


def search(keyword: str, max_results: int = 500, sleep: float = 6.5) -> list[dict]:
    out: list[dict] = []
    start = 0
    while len(out) < max_results:
        params = {"keywordSearch": keyword, "resultsPerPage": min(2000, max_results - len(out)), "startIndex": start}
        resp = requests.get(API, params=params, timeout=60)
        if resp.status_code == 403:
            raise RuntimeError("NVD 限速，等 30s 或申请 API key（env NVD_API_KEY）")
        resp.raise_for_status()
        data = resp.json()
        vulns = data.get("vulnerabilities") or []
        if not vulns:
            break
        out.extend(_to_cve(v) for v in vulns)
        start += len(vulns)
        if start >= data.get("totalResults", 0):
            break
        time.sleep(sleep)
    return out[:max_results]
