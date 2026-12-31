# NetPulse Actions 附件、日志与任务补全报告

- 生成时间：2026-12-31 20:17:07 UTC
- 上游：https://github.com/ErelicSeven/netpulse
- 镜像：https://github.com/Xihuan520/netpulse
- 补全 Release：https://github.com/Xihuan520/netpulse/releases/tag/supplement-actions-20261231-201650
- 归档提交：`cdf03bf0ff2b09946dec46d9e6f01945a8efba76`

## 结论

- Workflow 运行：**6**
- 任务：**6**；成功保存日志：**6**
- GitHub Actions 制品：**3**；失败：**0**。
- 上游 GitHub Releases 与 Tags 均为 0；本阶段保存的是 Actions 构建产物，以及源码仓库 `dist/NetPulse-unsigned.ipa.zip` 中已跟踪的 IPA ZIP。
- 没有发现子模块（无 `.gitmodules`）；上游 Wiki 未初始化（`.wiki.git` 返回 Repository not found），因此没有可迁移的 Wiki 页面。
- 所有下载文件均保留原始文件名、大小、SHA-256、ZIP 条目清单和失败诊断；旧 Release、旧附件、旧提交和本地历史文件未删除。

## Actions 制品

| Run | 提交 | 结论 | 制品 ID | 大小 | 外层 ZIP SHA-256 | ZIP 条目 | 内部 IPA SHA-256 | 与源码内 IPA 相同 |
|---:|---|---|---:|---:|---|---:|---|---|
| 49210631159 | `5fea3d204b` | success | 16716284200 | 393761 | `06132f521528981b` | 1 | `9804e4dbbe650c7a` | 否/无法校验 |
| 49206774271 | `d1c9342602` | success | 16714966539 | 362886 | `9e63976f190d286b` | 1 | `ab77fa7b52ba948c` | 是 |
| 49204073031 | `9a6dbab871` | success | 16712988813 | 327679 | `278ecc967365557d` | 1 | `5683f313e68857ad` | 否/无法校验 |

## 源码仓库内已跟踪二进制

- 路径：`dist/NetPulse-unsigned.ipa.zip`
- 大小：**362886 bytes**
- SHA-256：`9e63976f190d286b6eb4caa973138b575116eb8a845351ab8fc87d21ab4c08b1`
- ZIP 校验：通过，条目数：1
- Release ZIP 附件名：`NetPulse-unsigned.source-tree-9e63976f190d-20261231-201650.zip`
- 解包后 IPA：`NetPulse-source-tree-9e63976f190d.ipa`
- 解包 IPA 大小：**366213 bytes**；SHA-256：`ab77fa7b52ba948c7c8826422d4a9b8880dd051744d5c14ce65ec8ab8820418e`
- Release IPA 附件名：`NetPulse-unsigned.source-tree-9e63976f190d-20261231-201650.ipa`

## 失败/不可用记录

本阶段没有抓取失败项。

## 复跑与校验

```bash
python3 mirror/scripts/netpulse_actions_supplement.py \
  --run-dir /home/user/netpulse-mirror-20261231-200712 --up ErelicSeven/netpulse --target Xihuan520/netpulse
cd <release-archive-directory> && sha256sum -c SHA256SUMS.txt
git bundle verify netpulse-all-refs-*.bundle
```

Release 中的 IPA/ZIP 附件位于归档目录的 `release-assets/` 子目录；校验清单使用相对路径，必须在归档根目录执行。

## 许可证说明

上游仓库未检测到 `LICENSE` 文件；源码、二进制和历史的版权仍归原作者所有。本归档仅用于完整备份、来源核验和离线恢复，不构成新增授权或二次分发许可。
