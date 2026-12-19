"""Проверка новых версий на GitHub Releases."""
import json
import urllib.request

RELEASES_API = "https://api.github.com/repos/SEKTANTTA/SEKTANT-Installer/releases/latest"
RELEASES_PAGE = "https://github.com/SEKTANTTA/SEKTANT-Installer/releases"

def latest_release(current_version):
    request = urllib.request.Request(
        RELEASES_API,
        headers={"Accept":"application/vnd.github+json","User-Agent":"SEKTANT-Installer"},
    )
    with urllib.request.urlopen(request, timeout=8) as response:
        data = json.loads(response.read().decode("utf-8"))
    tag = str(data.get("tag_name", "")).lstrip("v")
    return {"version":tag, "url":data.get("html_url", RELEASES_PAGE), "available": bool(tag and tag != current_version)}
