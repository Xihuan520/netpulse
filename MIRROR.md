# netpulse 完整镜像归档

- 上游仓库：https://github.com/ErelicSeven/netpulse
- 镜像仓库：https://github.com/Xihuan520/netpulse
- 归档生成时间：2026-12-31 20:08:17 UTC
- 上游默认分支：`main`
- 上游 HEAD：`5fea3d204bc986ffbc3b1a8ba2245173405cc5e7`
- 镜像归档 Release：https://github.com/Xihuan520/netpulse/releases/tag/mirror-archive-20261231-200712

## 已保留内容

- Git 提交总数（含全部可达引用）：**6**
- 分支：**1**；标签：**0**；PR 引用：**0**
- Issue：**0**；PR：**0**；评论、时间线、Review、Review 评论、改动文件和提交均已导出。
- 外部链接：**0**；成功下载的可识别附件：**0**；失败：**0**。
- Wiki：`上游无可用 Wiki 或已关闭`。
- GitHub Actions 运行记录、工作流定义和可取得的日志已保存。
- 归档 Release 包含 Git Bundle、源码包、完整元数据包、SHA256 校验和与机器可读验证报告。

## 目录

```text
mirror/github/           # 仓库、Release、标签、分支、Actions 等 API 元数据
mirror/issues/           # Issue 正文、评论和时间线
mirror/pulls/            # PR 正文、评论、Review、文件和提交
mirror/attachments/       # 可直接下载的图片、文档、压缩包和 Release 附件
mirror/wiki/             # Wiki Git 历史（如存在）
mirror/external-urls.json # 源码中提取的全部外部 URL
mirror/INDEX.md          # Issue/PR 总索引
mirror/scripts/          # 可复跑的自动化脚本
```

## 复跑与校验

```bash
python3 mirror/scripts/netpulse_full_mirror.py \
  --up ErelicSeven/netpulse --target Xihuan520/netpulse --repo netpulse \
  --run-root /home/user
sha256sum -c SHA256SUMS.txt
git bundle verify <bundle-file>
```

## 边界与失败记录

本镜像不在线创建或改写上游 Issue/PR；协作数据以 JSON、补丁和 Git 引用形式归档。
若附件因上游删除、签名过期、权限不足或第三方限流无法取得，会保留 URL、HTTP 错误和失败清单，不会伪造文件或删除既有归档。

### 本次抓取失败/不可用项

- `actions-run-49210631159`：expected list from repos/ErelicSeven/netpulse/actions/runs/49210631159/jobs page 1
- `actions-run-49206774271`：expected list from repos/ErelicSeven/netpulse/actions/runs/49206774271/jobs page 1
- `actions-run-49204073031`：expected list from repos/ErelicSeven/netpulse/actions/runs/49204073031/jobs page 1
- `actions-run-49203659879`：expected list from repos/ErelicSeven/netpulse/actions/runs/49203659879/jobs page 1
- `actions-run-49203204271`：expected list from repos/ErelicSeven/netpulse/actions/runs/49203204271/jobs page 1
- `actions-run-49203148541`：expected list from repos/ErelicSeven/netpulse/actions/runs/49203148541/jobs page 1

## 许可证

上游许可证：**未识别**；源码与历史的版权归属原作者，详见上游 `LICENSE`。

## 最终镜像提交

`f608059f729c10c58100a363a82c034e6005fb44`

<!-- netpulse-supplement-v1 -->
## 第二阶段补全：Actions 制品、日志与任务

- 补全报告：[`SUPPLEMENT.md`](./SUPPLEMENT.md)
- 补全 Release：https://github.com/Xihuan520/netpulse/releases/tag/supplement-actions-20261231-201145
- Workflow 任务日志：`mirror/actions/logs/`
- Actions 原始制品：`mirror/attachments/github-actions/`
- 源码内 IPA ZIP：`mirror/attachments/source-tree/`
- 本阶段失败数：**9**。

<!-- netpulse-supplement-20261231-201650 -->
## 第二阶段补全：Actions 制品、日志与任务

- 补全报告：[`SUPPLEMENT.md`](./SUPPLEMENT.md)
- 补全 Release：https://github.com/Xihuan520/netpulse/releases/tag/supplement-actions-20261231-201650
- Workflow 任务日志：`mirror/actions/logs/`
- Actions 原始制品：`mirror/attachments/github-actions/`
- 源码内 IPA ZIP：`mirror/attachments/source-tree/`
- 本阶段失败数：**0**。
