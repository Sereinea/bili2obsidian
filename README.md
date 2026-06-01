# bili2obsidian

将 B站视频信息提取为结构化 Markdown，导入 Obsidian 知识库。

## 功能

- 通过 B站公开 API 获取视频元数据（标题、UP主、简介、标签、播放数据等）
- 生成含 YAML frontmatter 的 Markdown，兼容 Obsidian Properties 与 Dataview 查询
- 支持单视频和批量导入，已存在的视频自动跳过
- 配合 Obsidian Shell Commands 插件可实现一键导入

## 环境要求

- Python 3.9+
- [requests](https://pypi.org/project/requests/)

## 安装

```bash
git clone https://github.com/Sereinea/bili2obsidian.git
cd bili2obsidian
pip install -r requirements.txt
```

## 用法

```bash
# 单个视频
python bili2obsidian.py --bvid BV1xx411c7mD -o "D:/Obsidian Vault/视频笔记/"

# 批量导入 — bv_list.txt 里每行一个 BV 号或链接
python bili2obsidian.py --file bv_list.txt -o "D:/Obsidian Vault/视频笔记/"

# 预览模式，不实际写入
python bili2obsidian.py --file bv_list.txt --dry-run
```

`bv_list.txt` 格式随意，脚本会自动提取 `BV1` 开头的 12 位字符：

```
BV1xx411c7mD
https://www.bilibili.com/video/BV1GJ411x7h7
BV1XWV56FEa4
```

## 参数说明

| 参数 | 说明 |
|---|---|
| `--bvid` | 单个 BV 号 |
| `--file` | 包含 BV 号的文本文件 |
| `-o`, `--output` | 输出目录，默认 `./B站笔记` |
| `--force` | 强制覆盖已存在的文件 |
| `--dry-run` | 预览模式，不写入文件 |
| `--delay` | 批量请求间隔秒数，默认 1.5 |

## 生成格式

```markdown
---
bvid: "BV1xx411c7mD"
title: "视频标题"
author: "UP主名"
duration: 213
date: 2024-01-15
views: 12345
tags: ["标签1", "标签2"]
---

## 简介
视频完整描述...

## 标签
`标签1` `标签2`

## 数据概览
| 指标 | 数值 |
|------|------|
| 播放 | 1.2万 |
...

## 封面
![](https://...)

## 嵌入
<iframe src="..." allowfullscreen></iframe>
```

## Obsidian 集成

安装 [Shell Commands](obsidian://show-plugin?id=obsidian-shellcommands) 插件后，可将脚本注册为 Obsidian 命令，在编辑器中按快捷键弹出输入框、输入 BV 号即可导入。

配置要点：
1. 创建自定义变量 `bv`，类型为 prompt
2. 新建 Shell 命令，命令内容：
   ```
   python D:\First-CC\bili2obsidian.py --bvid "{{_bv}}" -o "D:\Obsidian Lib\B站笔记"
   ```
3. 在 Preactions 中关联 prompt 并启用

详见项目仓库示例配置。

## 配合 Dataview

在 Obsidian 中创建一个索引页面：

```markdown
## 视频库
```dataview
TABLE date, author, duration_display AS "时长", views
FROM "B站笔记"
SORT date DESC
```
```
