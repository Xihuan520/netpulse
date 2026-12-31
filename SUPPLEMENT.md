# NetPulse Actions 附件、日志与任务补全报告

- 生成时间：2026-12-31 20:13:01 UTC
- 上游：https://github.com/ErelicSeven/netpulse
- 镜像：https://github.com/Xihuan520/netpulse
- 补全 Release：https://github.com/Xihuan520/netpulse/releases/tag/supplement-actions-20261231-201216
- 归档提交：`0a04ee7a73aa881935dfaaf7295e96ef02c620c8`

## 结论

- Workflow 运行：**6**
- 任务：**6**；成功保存日志：**6**
- GitHub Actions 制品：**3**；失败：**0**。
- 上游 GitHub Releases 与 Tags 均为 0；本阶段保存的是 Actions 构建产物，以及源码仓库 `dist/NetPulse-unsigned.ipa.zip` 中已跟踪的 IPA ZIP。
- 没有发现子模块（无 `.gitmodules`）；上游 Wiki 未初始化（`.wiki.git` 返回 Repository not found），因此没有可迁移的 Wiki 页面。
- 所有下载文件均保留原始文件名、大小、SHA-256、ZIP 条目清单和失败诊断；旧 Release、旧附件、旧提交和本地历史文件未删除。

## Actions 制品

| Run | 提交 | 结论 | 制品 ID | 大小 | SHA-256 | ZIP 条目 | 与源码内 IPA 相同 |
|---:|---|---|---:|---:|---|---:|---|
| 49210631159 | `5fea3d204b` | success | 16716284200 | 393761 | `06132f521528981b` | 1 | 否/无法校验 |
| 49206774271 | `d1c9342602` | success | 16714966539 | 362886 | `9e63976f190d286b` | 1 | 是 |
| 49204073031 | `9a6dbab871` | success | 16712988813 | 327679 | `278ecc967365557d` | 1 | 否/无法校验 |

## 源码仓库内已跟踪二进制

- 路径：`dist/NetPulse-unsigned.ipa.zip`
- 大小：**362886 bytes**
- SHA-256：`9e63976f190d286b6eb4caa973138b575116eb8a845351ab8fc87d21ab4c08b1`
- ZIP 校验：通过，条目数：1
- Release 附件名：`NetPulse-unsigned.source-tree-9e63976f190d-20261231-201216.zip`

## 失败/不可用记录

本阶段没有抓取失败项。

## 复跑与校验

```bash
python3 mirror/scripts/netpulse_actions_supplement.py \
  --run-dir /home/user/netpulse-mirror-20261231-200712 --up ErelicSeven/netpulse --target Xihuan520/netpulse
sha256sum -c SHA256SUMS.txt
git bundle verify netpulse-all-refs-*.bundle
```

## 许可证说明

上游仓库未检测到 `LICENSE` 文件；源码、二进制和历史的版权仍归原作者所有。本归档仅用于完整备份、来源核验和离线恢复，不构成新增授权或二次分发许可。
