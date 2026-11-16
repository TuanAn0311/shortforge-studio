"""Export ready-to-post metadata and optional user-configured delivery."""
from __future__ import annotations

import json
from pathlib import Path
import shutil
from urllib.parse import quote, urlsplit, parse_qsl, urlencode, urlunsplit
from urllib.request import Request, urlopen


def publishing_metadata(cfg: dict, brief: dict | None = None) -> dict:
    from media.speech_text import visible_text
    brief = brief or {}
    raw = cfg.get("publishing") or {}
    if not isinstance(raw, dict):
        raw = {}
    title = str((cfg.get("title") or {}).get("text") or brief.get("title") or "Video mới")[:100]
    supplied = raw.get("titles") if isinstance(raw, dict) else None
    titles = [str(x).strip()[:100] for x in (supplied or []) if str(x).strip()] if isinstance(supplied, list) else []
    titles = list(dict.fromkeys(titles))
    for fallback in (title, f"Bạn đã biết? {title}"[:100], f"Cùng tìm hiểu: {title}"[:100]):
        if len(titles) >= 3:
            break
        if fallback not in titles:
            titles.append(fallback)
    tags = raw.get("hashtags") or cfg.get("hashtags") or brief.get("hashtags") or ["#shorts", "#reels"]
    if not isinstance(tags, list):
        tags = str(tags).split()
    hashtags = list(dict.fromkeys("#" + "".join(str(tag).lstrip("#").split()) for tag in tags if str(tag).strip().lstrip("#")))[:20]
    return {"titles": [visible_text(text) for text in titles[:3]],
            "description": visible_text(raw.get("description") or cfg.get("caption") or brief.get("caption") or title),
            "hashtags": [visible_text(tag) for tag in hashtags if visible_text(tag).strip("#")]}


def write_metadata(job: Path, cfg: dict, brief: dict | None = None) -> dict:
    metadata = publishing_metadata(cfg, brief)
    (job / "metadata.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    return metadata


def deliver_export(job: Path, settings, metadata: dict) -> dict:
    report = {"sync": "disabled", "webhook": "disabled", "errors": []}
    if settings.export_sync_dir:
        try:
            folder = settings.resolve(settings.export_sync_dir)
            folder.mkdir(parents=True, exist_ok=True)
            for name, ext in (("final.mp4", ".mp4"), ("caption.txt", ".txt"), ("metadata.json", ".metadata.json")):
                source = job / name
                target = folder / (job.name + ext)
                if source.exists() and source.resolve() != target.resolve():
                    temporary = target.with_name(target.name + ".partial")
                    shutil.copyfile(source, temporary)
                    temporary.replace(target)
            report["sync"] = "done"
        except OSError as exc:
            report["sync"] = "error"
            report["errors"].append(f"Đồng bộ thư mục: {type(exc).__name__}")
    if settings.webhook_enabled:
        try:
            url = settings.webhook_url
            parts = urlsplit(url)
            if parts.scheme != "https" or not parts.netloc:
                raise ValueError("Webhook phải dùng HTTPS")
            download = (settings.public_base_url.rstrip("/") + f"/api/jobs/{quote(job.name)}/video?download=1"
                        if settings.public_base_url else "")
            payload = {"event": "video.rendered", "job": job.name, "download_url": download,
                       "filename": job.name + ".mp4", "metadata": metadata}
            if settings.webhook_kind == "discord":
                query = dict(parse_qsl(parts.query))
                query["wait"] = "true"
                url = urlunsplit(parts._replace(query=urlencode(query)))
                payload = {"content": f"Đã render: {metadata['titles'][0]}\n{download or job.name + '.mp4'}"[:2000],
                           "allowed_mentions": {"parse": []}}
            request = Request(url, data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                              headers={"Content-Type": "application/json", "User-Agent": "ShortForge/1.0"}, method="POST")
            with urlopen(request, timeout=15) as response:
                if not 200 <= response.status < 300:
                    raise RuntimeError("Webhook rejected")
            report["webhook"] = "done"
        except Exception as exc:
            report["webhook"] = "error"
            # Webhook URLs contain tokens: never include exception URLs in logs/API responses.
            report["errors"].append(f"Webhook: {type(exc).__name__}")
    (job / "export_status.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report
