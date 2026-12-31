#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Append-only NetPulse Actions-artifact / log / job supplement.

The script never deletes Git history, releases, assets, artifacts or local
archives.  Every execution uses a fresh UTC stamp and a fresh release tag.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import tarfile
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def run(cmd: list[str], cwd: Path | str | None = None, check: bool = True,
        timeout: int = 1800) -> subprocess.CompletedProcess[str]:
    p = subprocess.run(
        [str(x) for x in cmd],
        cwd=str(cwd) if cwd else None,
        text=True,
        capture_output=True,
        timeout=timeout,
    )
    if check and p.returncode != 0:
        raise RuntimeError(
            f"command failed ({p.returncode}): {' '.join(map(str, cmd))}\n"
            f"stdout={p.stdout[-1500:]}\nstderr={p.stderr[-2200:]}"
        )
    return p


def gh(args: list[str], check: bool = True, timeout: int = 900) -> subprocess.CompletedProcess[str]:
    last = ""
    for attempt in range(5):
        p = run(["gh", *args], check=False, timeout=timeout)
        if p.returncode == 0:
            return p
        last = (p.stderr or p.stdout or "").strip()
        retryable = any(x in last.lower() for x in (
            "rate limit", "http 429", "http 500", "http 502", "http 503",
            "http 504", "timeout", "timed out", "connection reset", "eof",
        ))
        if not retryable or not check:
            if check:
                raise RuntimeError(f"gh failed: {last[:1800]}")
            return p
        time.sleep(2 + attempt * 3)
    if check:
        raise RuntimeError(f"gh failed after retries: {last[:1800]}")
    return p


def gh_json(path: str, method: str = "GET", body: dict[str, Any] | None = None) -> Any:
    args = ["api", path, "-X", method]
    if body:
        for key, value in body.items():
            if value is not None:
                args += ["-f", f"{key}={value}"]
    p = gh(args)
    text = p.stdout.strip()
    return json.loads(text) if text else None


def gh_paged(path: str, per_page: int = 100, max_pages: int = 100) -> list[Any]:
    out: list[Any] = []
    sep = "&" if "?" in path else "?"
    for page in range(1, max_pages + 1):
        p = gh(["api", f"{path}{sep}per_page={per_page}&page={page}"])
        data = json.loads(p.stdout)
        if not isinstance(data, list):
            raise RuntimeError(f"expected list from {path} page {page}: {type(data)}")
        if not data:
            break
        out.extend(data)
        if len(data) < per_page:
            break
    return out


def save_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def safe_name(value: str, maxlen: int = 150) -> str:
    cleaned = "".join("_" if c in '<>:"/\\|?*\x00' else c for c in str(value))
    cleaned = "".join(c for c in cleaned if c not in "\n\r\t")
    return cleaned.strip(" .")[:maxlen] or "unnamed"


def preserve_copy(src: Path, dst: Path, stamp: str) -> str:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        if dst.is_file() and sha256_file(src) == sha256_file(dst):
            return "cached"
        backup = dst.with_name(dst.name + f".replaced-{stamp}")
        i = 1
        while backup.exists():
            backup = dst.with_name(dst.name + f".replaced-{stamp}-{i}")
            i += 1
        shutil.copy2(dst, backup)
        shutil.copy2(src, dst)
        return f"replaced-preserved:{backup.name}"
    shutil.copy2(src, dst)
    return "copied"


def download_gh_api(url: str, dst: Path, expected_size: int | None, stamp: str) -> dict[str, Any]:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists() and dst.is_file() and dst.stat().st_size > 0:
        if expected_size is None or dst.stat().st_size == expected_size:
            return {"status": "cached", "size": dst.stat().st_size,
                    "sha256": sha256_file(dst)}
        backup = dst.with_name(dst.name + f".size-mismatch-{stamp}")
        i = 1
        while backup.exists():
            backup = dst.with_name(dst.name + f".size-mismatch-{stamp}-{i}")
            i += 1
        shutil.move(str(dst), str(backup))

    part = dst.with_name(dst.name + ".part")
    if part.exists():
        part.unlink()

    last_error = ""
    downloaded = False
    for attempt in range(4):
        p = subprocess.run(
            ["gh", "api", url],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=1800,
        )
        if p.returncode == 0 and p.stdout:
            part.write_bytes(p.stdout)
            downloaded = True
            break
        last_error = (p.stderr or p.stdout).decode("utf-8", "replace")[-1200:]
        retryable = any(x in last_error.lower() for x in (
            "rate limit", "http 429", "http 500", "http 502", "http 503",
            "http 504", "timeout", "timed out", "connection reset", "eof",
        ))
        if not retryable:
            break
        time.sleep(2 + attempt * 3)

    if not downloaded or not part.exists() or part.stat().st_size == 0:
        failed = dst.with_name(dst.name + f".failed-{stamp}")
        if part.exists():
            shutil.move(str(part), str(failed))
        return {"status": "download_failed", "error": last_error,
                "partial": str(failed) if failed.exists() else None}

    if expected_size is not None and part.stat().st_size != expected_size:
        bad = dst.with_name(dst.name + f".bad-size-{stamp}")
        shutil.move(str(part), str(bad))
        return {"status": "size_mismatch", "expected_size": expected_size,
                "actual_size": bad.stat().st_size, "partial": str(bad)}

    os.replace(part, dst)
    return {"status": "downloaded", "size": dst.stat().st_size,
            "sha256": sha256_file(dst)}


def zip_summary(path: Path) -> dict[str, Any]:
    try:
        with zipfile.ZipFile(path) as zf:
            bad = zf.testzip()
            entries = []
            for info in zf.infolist():
                entries.append({
                    "name": info.filename,
                    "size": info.file_size,
                    "compressed_size": info.compress_size,
                    "crc": f"{info.CRC:08x}",
                })
            return {
                "valid_zip": bad is None,
                "testzip_first_bad_file": bad,
                "entry_count": len(entries),
                "entries": entries,
            }
    except Exception as e:
        return {"valid_zip": False, "error": str(e), "entry_count": 0, "entries": []}


def safe_archive_member(name: str) -> bool:
    if not name or name.startswith("/") or name.startswith("\\"):
        return False
    parts = Path(name.replace("\\", "/")).parts
    return ".." not in parts


def extract_inner_file(zip_path: Path, out_dir: Path, output_stem: str,
                       stamp: str) -> dict[str, Any] | None:
    """Extract the single inner IPA/archive from a GitHub artifact ZIP."""
    out_dir.mkdir(parents=True, exist_ok=True)
    try:
        with zipfile.ZipFile(zip_path) as zf:
            infos = [
                info for info in zf.infolist()
                if not info.is_dir() and safe_archive_member(info.filename)
            ]
            if not infos:
                return None
            ipa_infos = [i for i in infos if i.filename.lower().endswith(".ipa")]
            chosen = ipa_infos[0] if ipa_infos else infos[0]
            data = zf.read(chosen)
        suffix = Path(chosen.filename).suffix or ".bin"
        if suffix.lower() not in {".ipa", ".zip", ".tar", ".gz", ".tgz"}:
            suffix = ".bin"
        dst = out_dir / f"{safe_name(output_stem)}{suffix}"
        if dst.exists():
            old_hash = sha256_file(dst)
            new_hash = hashlib.sha256(data).hexdigest()
            if old_hash != new_hash:
                backup = dst.with_name(dst.name + f".replaced-{stamp}")
                shutil.move(str(dst), str(backup))
        dst.write_bytes(data)
        return {
            "source_member": chosen.filename,
            "size": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
            "path": str(dst),
            "relative_path": str(dst.relative_to(dst.parents[3])),
        }
    except Exception as e:
        return {"error": str(e)[:800]}


class Supplement:
    def __init__(self, args: argparse.Namespace):
        self.run_dir = Path(args.run_dir).resolve()
        self.up = args.up.rstrip("/")
        self.target = args.target.rstrip("/")
        self.repo = args.repo or self.up.split("/")[-1]
        self.stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        self.work = self.run_dir / "work"
        self.meta = self.work / "mirror"
        self.github_meta = self.meta / "github"
        self.actions_meta = self.meta / "actions"
        self.jobs_dir = self.actions_meta / "jobs"
        self.logs_dir = self.actions_meta / "logs"
        self.artifacts_dir = self.meta / "attachments" / "github-actions"
        self.source_attach_dir = self.meta / "attachments" / "source-tree"
        self.extracted_ipa_dir = self.meta / "attachments" / "extracted-ipa"
        self.release_assets = self.run_dir / f"release-assets-supplement-{self.stamp}"
        self.archive_dir = self.run_dir / "archive"
        self.report_dir = self.run_dir / "report"
        self.script_dst = self.meta / "scripts" / "netpulse_actions_supplement.py"
        self.release_tag = f"supplement-actions-{self.stamp}"
        self.release_url = f"https://github.com/{self.target}/releases/tag/{self.release_tag}"
        self.failures: list[dict[str, Any]] = []
        self.downloads: list[dict[str, Any]] = []
        self.git_sha_before: str | None = None
        self.git_sha_after: str | None = None

        for d in (self.jobs_dir, self.logs_dir, self.artifacts_dir,
                  self.source_attach_dir, self.extracted_ipa_dir,
                  self.release_assets,
                  self.archive_dir, self.report_dir, self.meta / "scripts"):
            d.mkdir(parents=True, exist_ok=True)

    def record_failure(self, where: str, error: Any) -> None:
        item = {"where": where, "error": str(error)[:1600],
                "at": datetime.now(timezone.utc).isoformat()}
        self.failures.append(item)
        save_json(self.actions_meta / "supplement-failures.json", self.failures)
        log(f"WARN {where}: {str(error)[:240]}")

    def git(self, *args: str, check: bool = True,
            timeout: int = 1800) -> subprocess.CompletedProcess[str]:
        return run(["git", *args], cwd=self.work, check=check, timeout=timeout)

    def collect_actions(self) -> dict[str, Any]:
        log("collecting corrected jobs, logs and workflow artifacts")
        runs_path = self.github_meta / "actions-runs.json"
        if runs_path.exists():
            runs_data = json.loads(runs_path.read_text(encoding="utf-8"))
            runs = runs_data.get("workflow_runs", []) if isinstance(runs_data, dict) else []
        else:
            runs_data = gh_json(f"repos/{self.up}/actions/runs?per_page=100")
            save_json(runs_path, runs_data)
            runs = runs_data.get("workflow_runs", []) if isinstance(runs_data, dict) else []

        all_artifacts_data = gh_json(
            f"repos/{self.up}/actions/artifacts?per_page=100"
        )
        all_artifacts = (
            all_artifacts_data.get("artifacts", [])
            if isinstance(all_artifacts_data, dict)
            else []
        )
        save_json(self.github_meta / "actions-artifacts-all.json", all_artifacts_data)

        jobs_count = logs_count = artifact_count = 0
        for run_info in runs:
            rid = run_info["id"]
            head_sha = run_info.get("head_sha")
            try:
                jobs: list[dict[str, Any]] = []
                page = 1
                while True:
                    data = gh_json(
                        f"repos/{self.up}/actions/runs/{rid}/jobs"
                        f"?per_page=100&page={page}"
                    )
                    save_json(self.jobs_dir / f"{rid}-page-{page}.json", data)
                    chunk = data.get("jobs", []) if isinstance(data, dict) else []
                    jobs.extend(chunk)
                    if len(chunk) < 100:
                        break
                    page += 1
                save_json(self.jobs_dir / f"{rid}.json", {
                    "run_id": rid, "head_sha": head_sha, "jobs": jobs,
                })
                jobs_count += len(jobs)

                for job in jobs:
                    jid = job.get("id")
                    if not jid:
                        continue
                    log_path = self.logs_dir / f"{rid}-{jid}.log"
                    log_dl = download_gh_api(
                        f"repos/{self.up}/actions/jobs/{jid}/logs",
                        log_path, None, self.stamp,
                    )
                    if log_dl.get("status") in {"downloaded", "cached"}:
                        logs_count += 1
                    else:
                        self.record_failure(
                            f"job-log-{jid}",
                            log_dl.get("error") or "empty log",
                        )

                artifacts_data = gh_json(
                    f"repos/{self.up}/actions/runs/{rid}/artifacts?per_page=100"
                )
                artifacts = artifacts_data.get("artifacts", []) if isinstance(artifacts_data, dict) else []
                save_json(self.artifacts_dir / f"{rid}-artifacts-api.json", artifacts_data)
                for artifact in artifacts:
                    artifact_count += 1
                    aid = artifact["id"]
                    name = safe_name(artifact.get("name") or f"artifact-{aid}")
                    dst = self.artifacts_dir / f"{rid}-{aid}-{name}.zip"
                    dl = download_gh_api(
                        artifact["archive_download_url"], dst,
                        artifact.get("size_in_bytes"), self.stamp,
                    )
                    entry = {
                        "run_id": rid,
                        "head_sha": head_sha,
                        "run_conclusion": run_info.get("conclusion"),
                        "artifact": {
                            "id": aid,
                            "name": artifact.get("name"),
                            "size_in_bytes": artifact.get("size_in_bytes"),
                            "created_at": artifact.get("created_at"),
                            "expired": artifact.get("expired"),
                            "download_url": artifact.get("archive_download_url"),
                        },
                        "local_path": str(dst.relative_to(self.work)),
                        **dl,
                    }
                    if dl.get("status") not in {"downloaded", "cached"}:
                        self.record_failure(f"artifact-{aid}", dl.get("error") or dl.get("status"))
                        entry["zip"] = None
                    else:
                        entry["zip"] = zip_summary(dst)
                        if not entry["zip"].get("valid_zip"):
                            self.record_failure(f"artifact-zip-{aid}", entry["zip"].get("error") or "bad zip")
                        else:
                            extracted = extract_inner_file(
                                dst,
                                self.extracted_ipa_dir / f"run-{rid}",
                                f"NetPulse-run-{rid}-{str(head_sha or 'unknown')[:8]}",
                                self.stamp,
                            )
                            entry["extracted"] = extracted
                            if extracted and extracted.get("error"):
                                self.record_failure(
                                    f"artifact-extract-{aid}", extracted["error"]
                                )
                    self.downloads.append(entry)
                    save_json(self.artifacts_dir / f"{rid}-{aid}-manifest.json", entry)
            except Exception as e:
                self.record_failure(f"actions-run-{rid}", e)

        summary = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "upstream": self.up,
            "workflow_runs": len(runs),
            "jobs": jobs_count,
            "job_logs": logs_count,
            "artifacts_listed": len(all_artifacts),
            "artifacts_downloaded": artifact_count,
            "downloads": self.downloads,
            "failures": self.failures,
        }
        save_json(self.actions_meta / "actions-summary.json", summary)
        return summary

    def archive_tracked_binary(self) -> dict[str, Any]:
        src = self.work / "dist" / "NetPulse-unsigned.ipa.zip"
        if not src.exists():
            self.record_failure("tracked-ipa", "dist/NetPulse-unsigned.ipa.zip missing")
            return {"ok": False, "error": "missing"}

        digest = sha256_file(src)
        short = digest[:12]
        src_manifest = {
            "path": str(src.relative_to(self.work)),
            "size": src.stat().st_size,
            "sha256": digest,
            "zip": zip_summary(src),
        }
        save_json(self.source_attach_dir / "tracked-ipa-manifest.json", src_manifest)

        copied = preserve_copy(
            src,
            self.source_attach_dir / f"NetPulse-unsigned.source-tree-{short}.zip",
            self.stamp,
        )
        release_name = f"NetPulse-unsigned.source-tree-{short}-{self.stamp}.zip"
        preserve_copy(src, self.release_assets / release_name, self.stamp)
        src_manifest["release_asset"] = release_name
        src_manifest["copy_action"] = copied

        extracted = extract_inner_file(
            src, self.extracted_ipa_dir / "source-tree",
            f"NetPulse-source-tree-{short}", self.stamp,
        )
        src_manifest["extracted"] = extracted
        if extracted and not extracted.get("error"):
            ipa_name = f"NetPulse-unsigned.source-tree-{short}-{self.stamp}.ipa"
            preserve_copy(Path(extracted["path"]), self.release_assets / ipa_name, self.stamp)
            src_manifest["release_ipa_asset"] = ipa_name
        elif extracted and extracted.get("error"):
            self.record_failure("tracked-ipa-extract", extracted["error"])

        for item in self.downloads:
            if item.get("sha256") == digest:
                item["matches_tracked_source_tree"] = True
        return src_manifest

    def write_reports(self, actions_summary: dict[str, Any], binary: dict[str, Any],
                      commit_sha: str | None = None) -> None:
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        lines = [
            "# NetPulse Actions 附件、日志与任务补全报告", "",
            f"- 生成时间：{now}",
            f"- 上游：https://github.com/{self.up}",
            f"- 镜像：https://github.com/{self.target}",
            f"- 补全 Release：{self.release_url}",
            f"- 归档提交：`{commit_sha or '待提交'}`", "",
            "## 结论", "",
            f"- Workflow 运行：**{actions_summary['workflow_runs']}**",
            f"- 任务：**{actions_summary['jobs']}**；成功保存日志：**{actions_summary['job_logs']}**",
            f"- GitHub Actions 制品：**{actions_summary['artifacts_downloaded']}**；"
            f"失败：**{len(self.failures)}**。",
            "- 上游 GitHub Releases 与 Tags 均为 0；本阶段保存的是 Actions 构建产物，"
            "以及源码仓库 `dist/NetPulse-unsigned.ipa.zip` 中已跟踪的 IPA ZIP。",
            "- 没有发现子模块（无 `.gitmodules`）；上游 Wiki 未初始化（`.wiki.git` 返回 Repository not found），"
            "因此没有可迁移的 Wiki 页面。",
            "- 所有下载文件均保留原始文件名、大小、SHA-256、ZIP 条目清单和失败诊断；"
            "旧 Release、旧附件、旧提交和本地历史文件未删除。", "",
            "## Actions 制品", "",
            "| Run | 提交 | 结论 | 制品 ID | 大小 | 外层 ZIP SHA-256 | ZIP 条目 | 内部 IPA SHA-256 | 与源码内 IPA 相同 |",
            "|---:|---|---|---:|---:|---|---:|---|---|",
        ]
        for item in self.downloads:
            artifact = item.get("artifact", {})
            zinfo = item.get("zip") or {}
            extracted = item.get("extracted") or {}
            sha = item.get("sha256") or item.get("error", "")
            inner_sha = extracted.get("sha256", "") if not extracted.get("error") else f"extract-error"
            entries = zinfo.get("entry_count", 0) if zinfo.get("valid_zip") else f"invalid:{zinfo.get('error','')}"
            same = "是" if item.get("matches_tracked_source_tree") else "否/无法校验"
            lines.append(
                f"| {item.get('run_id')} | `{str(item.get('head_sha') or '')[:10]}` | "
                f"{item.get('run_conclusion')} | {artifact.get('id')} | "
                f"{artifact.get('size_in_bytes')} | `{sha[:16]}` | {entries} | "
                f"`{inner_sha[:16]}` | {same} |"
            )

        if binary.get("ok", True):
            lines += [
                "", "## 源码仓库内已跟踪二进制", "",
                f"- 路径：`{binary.get('path')}`",
                f"- 大小：**{binary.get('size')} bytes**",
                f"- SHA-256：`{binary.get('sha256')}`",
                f"- ZIP 校验：{'通过' if binary.get('zip', {}).get('valid_zip') else '失败'}，"
                f"条目数：{binary.get('zip', {}).get('entry_count')}",
                f"- Release ZIP 附件名：`{binary.get('release_asset')}`",
            ]
            extracted = binary.get("extracted") or {}
            if extracted and not extracted.get("error"):
                lines += [
                    f"- 解包后 IPA：`{Path(extracted.get('path', '')).name}`",
                    f"- 解包 IPA 大小：**{extracted.get('size')} bytes**；"
                    f"SHA-256：`{extracted.get('sha256')}`",
                    f"- Release IPA 附件名：`{binary.get('release_ipa_asset')}`",
                ]
            elif extracted.get("error"):
                lines.append(f"- IPA 解包失败：`{extracted.get('error')}`")

        if self.failures:
            lines += ["", "## 失败/不可用记录", ""]
            for f in self.failures:
                lines.append(f"- `{f['where']}`：{f['error']}")
        else:
            lines += ["", "## 失败/不可用记录", "", "本阶段没有抓取失败项。"]

        lines += [
            "", "## 复跑与校验", "",
            "```bash",
            f"python3 mirror/scripts/{self.script_dst.name} \\",
            f"  --run-dir {self.run_dir} --up {self.up} --target {self.target}",
            "cd <release-archive-directory> && sha256sum -c SHA256SUMS.txt",
            "git bundle verify netpulse-all-refs-*.bundle",
            "```", "",
            "Release 中的 IPA/ZIP 附件位于归档目录的 `release-assets/` 子目录；"
            "校验清单使用相对路径，必须在归档根目录执行。",
            "",
            "## 许可证说明", "",
            "上游仓库未检测到 `LICENSE` 文件；源码、二进制和历史的版权仍归原作者所有。"
            "本归档仅用于完整备份、来源核验和离线恢复，不构成新增授权或二次分发许可。",
            "",
        ]
        text = "\n".join(lines)
        (self.work / "SUPPLEMENT.md").write_text(text, encoding="utf-8")
        (self.meta / "SUPPLEMENT.md").write_text(text, encoding="utf-8")

        marker = f"<!-- netpulse-supplement-{self.stamp} -->"
        mirror_path = self.work / "MIRROR.md"
        old = mirror_path.read_text(encoding="utf-8") if mirror_path.exists() else ""
        if marker not in old:
            append = [
                "", marker,
                "## 第二阶段补全：Actions 制品、日志与任务", "",
                f"- 补全报告：[`SUPPLEMENT.md`](./SUPPLEMENT.md)",
                f"- 补全 Release：{self.release_url}",
                f"- Workflow 任务日志：`mirror/actions/logs/`",
                f"- Actions 原始制品：`mirror/attachments/github-actions/`",
                f"- 源码内 IPA ZIP：`mirror/attachments/source-tree/`",
                f"- 本阶段失败数：**{len(self.failures)}**。",
                "",
            ]
            mirror_path.write_text(old.rstrip() + "\n" + "\n".join(append), encoding="utf-8")

    def commit_docs(self, message: str) -> str | None:
        self.git("config", "user.name", "Xihuan520")
        self.git("config", "user.email", "624015796@qq.com")
        self.git("fetch", "origin", "--tags", timeout=1800)
        self.git("checkout", "main")
        self.git("pull", "--ff-only", "origin", "main", timeout=1800)
        self.git("add", "mirror/actions", "mirror/attachments",
                 "mirror/github", "mirror/scripts", "mirror/STATS.json",
                 "MIRROR.md", "SUPPLEMENT.md", "mirror/SUPPLEMENT.md")
        status = self.git("status", "--porcelain").stdout.strip()
        if not status:
            return None
        self.git("commit", "-m", message)
        sha = self.git("rev-parse", "HEAD").stdout.strip()
        self.git("push", "origin", f"HEAD:refs/heads/main", timeout=1800)
        return sha

    def update_stats(self, actions_summary: dict[str, Any], binary: dict[str, Any]) -> None:
        stats_path = self.meta / "STATS.json"
        stats = json.loads(stats_path.read_text(encoding="utf-8")) if stats_path.exists() else {}
        stats["supplement"] = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "release_tag": self.release_tag,
            "release_url": self.release_url,
            "workflow_runs": actions_summary["workflow_runs"],
            "jobs": actions_summary["jobs"],
            "job_logs": actions_summary["job_logs"],
            "actions_artifacts": actions_summary["artifacts_downloaded"],
            "artifact_failures": sum(
                x.get("status") not in {"downloaded", "cached"}
                for x in actions_summary["downloads"]
            ),
            "tracked_binary": binary,
            "failures": len(self.failures),
        }
        save_json(stats_path, stats)

    def create_archives(self, commit_sha: str) -> list[Path]:
        short = commit_sha[:12]
        source = self.archive_dir / f"{self.repo}-source-{short}-{self.stamp}.tar.gz"
        run([
            "git", "archive", "--format=tar.gz",
            f"--prefix={self.repo}-{short}/", "-o", str(source), "HEAD",
        ], cwd=self.work, timeout=1800)

        metadata = self.archive_dir / f"{self.repo}-github-metadata-{self.stamp}.tar.gz"
        with tarfile.open(metadata, "w:gz") as tf:
            tf.add(self.meta, arcname=f"{self.repo}-mirror")

        bare = self.run_dir / "bare.git"
        if bare.exists():
            run([
                "git", "--git-dir", str(bare), "fetch", "target",
                "+refs/heads/*:refs/heads/*",
                "+refs/tags/*:refs/tags/*",
            ], timeout=1800)
        bundle = self.archive_dir / f"{self.repo}-all-refs-{self.stamp}.bundle"
        run([
            "git", "--git-dir", str(bare), "bundle", "create", str(bundle), "--all",
        ], timeout=1800)

        report_copy = self.archive_dir / "SUPPLEMENT.md"
        shutil.copy2(self.work / "SUPPLEMENT.md", report_copy)
        script_copy = self.archive_dir / self.script_dst.name
        shutil.copy2(Path(__file__), script_copy)

        files = [source, metadata, bundle, report_copy, script_copy]
        for item in self.downloads:
            local = self.work / item["local_path"]
            artifact = item.get("artifact", {})
            if local.exists():
                dst_name = (
                    f"NetPulse-actions-run-{item.get('run_id')}-"
                    f"artifact-{artifact.get('id')}-{safe_name(local.name)}"
                )
                preserve_copy(local, self.release_assets / dst_name, self.stamp)

            extracted_path = (item.get("extracted") or {}).get("path")
            if extracted_path and Path(extracted_path).exists():
                extracted_src = Path(extracted_path)
                ipa_name = (
                    f"NetPulse-actions-run-{item.get('run_id')}-"
                    f"artifact-{artifact.get('id')}-"
                    f"{extracted_src.name}"
                )
                preserve_copy(
                    extracted_src, self.release_assets / ipa_name, self.stamp
                )

        asset_archive_dir = self.archive_dir / "release-assets"
        asset_archive_dir.mkdir(parents=True, exist_ok=True)
        for asset in sorted(self.release_assets.iterdir()):
            if asset.is_file() and asset.suffix.lower() in {".zip", ".ipa"}:
                archived = asset_archive_dir / asset.name
                preserve_copy(asset, archived, self.stamp)
                files.append(archived)

        # Deduplicate by resolved path and keep only non-empty regular files.
        unique: list[Path] = []
        seen: set[str] = set()
        for f in files:
            rp = str(f.resolve())
            if rp not in seen and f.is_file() and f.stat().st_size > 0:
                seen.add(rp)
                unique.append(f)
        checksums = {
            str(f.relative_to(self.archive_dir)): sha256_file(f)
            for f in unique
        }
        save_json(self.archive_dir / "SHA256SUMS.json", checksums)
        (self.archive_dir / "SHA256SUMS.txt").write_text(
            "\n".join(f"{h}  {n}" for n, h in sorted(checksums.items())) + "\n",
            encoding="utf-8",
        )
        return unique

    def upload_release(self, files: list[Path]) -> dict[str, Any]:
        body = f"""## NetPulse Actions 制品与日志补全 {self.stamp}

- 上游：https://github.com/{self.up}
- 镜像：https://github.com/{self.target}
- 归档提交：`{self.git_sha_after}`
- 本 Release 追加保存原始 Actions 制品、任务日志、源码内 IPA、完整元数据、源码快照、Git Bundle 和校验值。
- 此前 Release 与附件均保留；同名新文件使用新的时间戳，不做删除。

### 主要资产

- `{self.repo}-source-*.tar.gz`：包含镜像元数据和源码内构建产物的完整源码快照。
- `{self.repo}-github-metadata-*.tar.gz`：GitHub API、Actions 日志/制品清单、Issue/PR/Wiki 状态等。
- `{self.repo}-all-refs-*.bundle`：全部 Git 引用。
- `NetPulse-*.zip`：GitHub Actions 原始制品或源码树中已跟踪的 IPA ZIP。
- `SUPPLEMENT.md`：本次补全报告。
- `SHA256SUMS.txt`：归档校验值。
"""
        notes = self.archive_dir / "RELEASE-NOTES-SUPPLEMENT.md"
        notes.write_text(body, encoding="utf-8")

        existing = gh([
            "release", "view", self.release_tag, "--repo", self.target, "--json", "id",
        ], check=False)
        if existing.returncode != 0:
            gh([
                "release", "create", self.release_tag, "--repo", self.target,
                "--title", f"NetPulse Actions 附件补全 {self.stamp}",
                "--notes-file", str(notes),
            ])
        else:
            rel = json.loads(existing.stdout)
            gh_json(
                f"repos/{self.target}/releases/{rel['id']}", "PATCH",
                {"name": f"NetPulse Actions 附件补全 {self.stamp}", "body": body},
            )

        uploaded = []
        for f in files + [self.archive_dir / "SHA256SUMS.txt"]:
            log(f"uploading {f.name} ({f.stat().st_size} bytes)")
            gh([
                "release", "upload", self.release_tag, str(f),
                "--repo", self.target,
            ], timeout=3600)
            uploaded.append({"name": f.name, "size": f.stat().st_size,
                             "sha256": sha256_file(f)})

        rel = gh_json(f"repos/{self.target}/releases/tags/{self.release_tag}")
        remote_assets = [
            {"id": a.get("id"), "name": a.get("name"), "size": a.get("size"),
             "sha256": None, "download_url": a.get("browser_download_url")}
            for a in rel.get("assets", [])
        ]
        return {
            "release_id": rel.get("id"),
            "release_url": rel.get("html_url") or self.release_url,
            "uploaded": uploaded,
            "remote_assets": remote_assets,
        }

    def verify(self, files: list[Path], release_info: dict[str, Any]) -> dict[str, Any]:
        remote_main = self.git("ls-remote", "origin", "refs/heads/main").stdout.split()[0]
        local_main = self.git("rev-parse", "HEAD").stdout.strip()
        upstream_sha = self.git(
            "rev-parse", "upstream/main", check=False
        ).stdout.strip() if self.git("remote", "get-url", "upstream", check=False).returncode == 0 else None
        if not upstream_sha:
            p = run(["git", "ls-remote", f"https://github.com/{self.up}.git", "refs/heads/main"],
                    cwd=self.work, check=False)
            upstream_sha = p.stdout.split()[0] if p.returncode == 0 else None

        ancestor = None
        if upstream_sha:
            p = self.git("merge-base", "--is-ancestor", upstream_sha, "HEAD", check=False)
            ancestor = p.returncode == 0

        bundle = next(f for f in files if f.name.endswith(".bundle"))
        bundle_check = run(
            ["git", "--git-dir", str(self.run_dir / "bare.git"),
             "bundle", "verify", str(bundle)], check=False, timeout=1800,
        )
        sum_check = run(
            ["sha256sum", "-c", "SHA256SUMS.txt"],
            cwd=self.archive_dir, check=False, timeout=1800,
        )
        remote_names = {a["name"] for a in release_info["remote_assets"]}
        missing = [f.name for f in files if f.name not in remote_names]

        report = {
            "status": "completed_with_warnings" if (self.failures or missing or not ancestor or sum_check.returncode) else "complete",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "upstream": self.up,
            "target": self.target,
            "release_tag": self.release_tag,
            "release_url": release_info["release_url"],
            "upstream_sha": upstream_sha,
            "target_sha": local_main,
            "remote_main_sha": remote_main,
            "remote_matches_local": remote_main == local_main,
            "upstream_ancestor_preserved": ancestor,
            "bundle_verify": {
                "returncode": bundle_check.returncode,
                "stdout": bundle_check.stdout[-1500:],
                "stderr": bundle_check.stderr[-1500:],
            },
            "checksum_verify": {
                "returncode": sum_check.returncode,
                "stdout": sum_check.stdout[-2500:],
                "stderr": sum_check.stderr[-2500:],
            },
            "missing_release_assets": missing,
            "release": release_info,
            "failures": self.failures,
        }
        save_json(self.report_dir / "VERIFY-SUPPLEMENT.json", report)
        (self.report_dir / "VERIFY-SUPPLEMENT.txt").write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
        )

        verify_asset = self.archive_dir / "VERIFY-SUPPLEMENT.json"
        shutil.copy2(self.report_dir / "VERIFY-SUPPLEMENT.json", verify_asset)
        final_files = files + [self.archive_dir / "SHA256SUMS.txt", verify_asset]
        final_sums = {
            str(f.relative_to(self.archive_dir)): sha256_file(f)
            for f in final_files if f.exists()
        }
        (self.archive_dir / "SHA256SUMS-FINAL.txt").write_text(
            "\n".join(f"{h}  {n}" for n, h in sorted(final_sums.items())) + "\n",
            encoding="utf-8",
        )
        gh([
            "release", "upload", self.release_tag, str(verify_asset),
            "--repo", self.target,
        ], timeout=1800)
        gh([
            "release", "upload", self.release_tag,
            str(self.archive_dir / "SHA256SUMS-FINAL.txt"),
            "--repo", self.target,
        ], timeout=1800)

        for name in ("SUPPLEMENT.md", "VERIFY-SUPPLEMENT.json",
                     "SHA256SUMS.txt", "SHA256SUMS-FINAL.txt"):
            src = self.work / name if name == "SUPPLEMENT.md" else self.archive_dir / name
            if src.exists():
                shutil.copy2(src, self.report_dir / name)
        return report

    def run(self) -> dict[str, Any]:
        shutil.copy2(Path(__file__), self.script_dst)
        self.git_sha_before = self.git("rev-parse", "HEAD").stdout.strip()
        actions_summary = self.collect_actions()
        binary = self.archive_tracked_binary()
        self.update_stats(actions_summary, binary)
        self.write_reports(actions_summary, binary)

        first_sha = self.commit_docs("chore: archive actions logs and build artifacts")
        if first_sha:
            self.git_sha_after = first_sha
        else:
            self.git_sha_after = self.git("rev-parse", "HEAD").stdout.strip()

        # Include the final commit SHA in the human report, then make a small
        # second documentation commit. Git history remains append-only.
        self.write_reports(actions_summary, binary, self.git_sha_after)
        final_sha = self.commit_docs("docs: record netpulse supplement archive commit")
        if final_sha:
            self.git_sha_after = final_sha

        files = self.create_archives(self.git_sha_after)
        release_info = self.upload_release(files)
        report = self.verify(files, release_info)

        chat_dest = Path(os.environ.get(
            "NETPULSE_REPORT_DEST",
            "/home/user/Doubao/chats/38462631751822850/netpulse-mirror-report",
        ))
        chat_dest.mkdir(parents=True, exist_ok=True)
        stamp_dir = chat_dest / f"supplement-{self.stamp}"
        stamp_dir.mkdir(parents=True, exist_ok=True)
        for f in (self.work / "SUPPLEMENT.md",
                  self.report_dir / "VERIFY-SUPPLEMENT.json",
                  self.archive_dir / "SHA256SUMS.txt",
                  self.archive_dir / "SHA256SUMS-FINAL.txt"):
            if f.exists():
                shutil.copy2(f, stamp_dir / f.name)
        for f in self.release_assets.glob("*.zip"):
            shutil.copy2(f, stamp_dir / f.name)

        log(f"done: {report['status']} {self.release_url}")
        return report


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--up", default="ErelicSeven/netpulse")
    ap.add_argument("--target", default="Xihuan520/netpulse")
    ap.add_argument("--repo", default="netpulse")
    args = ap.parse_args()
    report = Supplement(args).run()
    return 0 if report.get("status") == "complete" else 2


if __name__ == "__main__":
    raise SystemExit(main())
