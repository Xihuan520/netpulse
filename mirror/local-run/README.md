# NetPulse 本地自动化运行证据

本目录保存云主机上的完整运行日志、校验报告、Release 说明、校验和、失败项复核以及 Actions 日志恢复记录。

## 最终结果

- 镜像仓库：<https://github.com/Xihuan520/netpulse>
- 最终 Release：<https://github.com/Xihuan520/netpulse/releases/tag/supplement-actions-20261231-201650>
- 最终提交：`7700c4e93608dabed418e5d9743b5a3569dea761`
- 最终校验状态：`complete`
- 独立 SHA256 校验：13 个归档文件全部通过
- Git Bundle 校验：通过
- 远端 `main` 与本地最终提交一致
- 上游提交均为目标仓库历史祖先

## 目录

- `logs/`：首次镜像、Actions 补抓、校验修正等各轮控制台日志。
- `report/`：首次及最终机器可读校验报告、文本报告和校验和。
- `supplemental-warning-review/`：早期 Actions 任务日志接口告警的复核、恢复出的完整构建日志和清单。
- `archive-text-evidence/`：Release 说明、MIRROR 报告、SHA256 清单、VERIFY JSON 等文本证据。

IPA、ZIP、Git Bundle、完整源码包和元数据包等二进制资产未重复提交到 Git 历史；它们保存在对应 GitHub Release 中。整个云主机运行目录（包含二进制、裸仓库、工作树、所有中间 Release 资产和聊天交付报告）另由 `complete-local-archive` Release 中的完整压缩包保存。

历史 Release、旧附件、旧标签、旧提交和本地中间文件均未删除。
