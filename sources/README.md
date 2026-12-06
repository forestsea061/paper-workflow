# 原始文献目录（Sources）

请将纳入研究的原始文献（PDF、OCR 文本摘录 `.txt`/`.md` 或 BibTeX 元数据）存放在本目录中，推荐按 `citation_key` 命名，例如：

- `sources/chen2024rct_example.pdf`
- `sources/chen2024rct_example.txt`

## 版权与 Git 提交提醒

1. 根 `.gitignore` 已默认忽略 `sources/*.pdf` 与 `sources/*.docx`，避免将受出版商版权保护的正式排版 PDF 误上传至公开 GitHub 仓库。
2. 如需在团队或 Clean-Room 独立审查会话中提供轻量文本对照，建议将公开摘录或纯文本解析稿（`.txt` / `.md`）保存在本地，或在私有环境使用；运行 `make audit-bundle` 时会自动把 `sources/` 中除本 `README.md` 外的文献材料打包进只读审查目录。
