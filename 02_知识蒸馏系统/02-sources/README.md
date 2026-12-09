# 来源与解析索引

- `registry.json`：45 份原始 PDF 的登记与文件校验信息。
- `parser-manifest.csv`：用户提供的解析清单，记录章节、源文件、页数、字符量、图片数和 VLM+OCR 模式。
- `parser-pages.jsonl`：从 45 份 `content_list_v2.json` 归一化的逐物理页文本，保留每个标题、段落、图片说明等页块的类型与坐标。
- `pages.jsonl` 与 `text/`：原有页级文本索引和按来源拆分的全文。

自动候选的 `source_id` 与页码对应 `registry.json` 和原始 PDF；原文摘录来自页索引/解析页块。解析文本可能含 OCR 错字，正式知识卡和引文仍须对照 PDF 原页。
