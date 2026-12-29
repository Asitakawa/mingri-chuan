# QQ 聊天记录导入工具

`scripts/parse_qq_chat.py` 是一个只在本机运行的导入工具。它不登录 QQ，不调用网络，也不尝试绕过 QQ 的聊天数据库加密。

## `.bak` 备份

QQ 的 `.bak` 文件是 ZIP 容器，里面通常有 `db/` 数据库和 `files/` 附件。数据库使用 QQ 专用的 `SQLite header 3` 格式，不能用 Python 的标准 SQLite 直接打开。工具会生成结构报告，明确标记可解析范围。

```powershell
python scripts/parse_qq_chat.py "C:\path\群聊.bak" --output-dir .local/qq-report
```

如果确实需要保留一个隔离副本，可以显式提取。这个操作可能产生和原 `.bak` 接近的磁盘占用，且会复制私密附件。

```powershell
python scripts/parse_qq_chat.py "C:\path\群聊.bak" --output-dir .local/qq-raw --extract-bak
```

工具不会从 `.bak` 生成聊天消息。需要先在 QQ 客户端用“聊天记录备份与恢复”恢复记录，再从消息管理器复制或导出目标群的 TXT、HTML、CSV 或 JSON。

## TXT、HTML、CSV、JSON 导出

```powershell
python scripts/parse_qq_chat.py "C:\path\群聊.txt" --output-dir .local/qq-import --anonymize
```

输出文件如下：

- `messages.jsonl`，每行一条标准化消息
- `summary.json`，参与人数、消息数量、活跃天数、首末时间和代表性分数

默认会把手机号、6–12 位 QQ 号和 URL 替换为占位符。只有在本机临时分析时才使用 `--keep-sensitive`。

支持 QQ 导出器使用的 CSV 列名 `时间`、`发送方`、`发送者`、`内容`，也支持下面这些常见文本形式：

```text
[2026-12-25 20:13] 群友甲：消息内容
2026-12-25 20:14 群友乙：另一条消息
2026-12-25 20:15
群友丙
第三条消息
```

第一版的“代表性分数”是透明的统计分数，按消息数和活跃天数计算，不会把偶然玩笑直接当成人格结论。后续妙妙屋游戏可以在人工确认这些统计结果后，再生成题目和匹配规则。

## 隐私边界

不要把 `.bak` 或未脱敏的导出文件提交 Git、上传服务器或发送给第三方。只导入获得允许使用的群聊内容，并先排除私聊、系统消息和不希望进入游戏的成员。

## 当前老婆/老公小游戏范围

用户确认游戏供群友直接游玩，使用导出时的 QQ 昵称。当前只选最多 20 名高活跃代表，不展示 QQ 号和聊天原句。游戏名称是“测测谁是你的老婆/老公”，提供简单 10 题、全面 20 题、六项指标雷达图、第一名和两位接近人选。

导出中没有找到“赤石小王”，因此按站长指定加入一张自定义卡，使用中性分数 50 并标记为手动卡，不伪造聊天统计。
