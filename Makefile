.DEFAULT_GOAL := help

PYTHON ?= python3
HISTORY_ROOT ?= profiles/history-edu/demo

.PHONY: help freeze verify-lock excel sync-from-excel validate release-check audit-bundle disclosure word pdf test clean \
       freeze-history excel-history sync-from-excel-history validate-history release-check-history audit-bundle-history

help:
	@echo "可用命令："
	@echo "  make freeze           计算 protocol.md 的 SHA-256 并写入 protocol.lock 冻结方案"
	@echo "  make verify-lock      校验 protocol.md 是否与冻结锁一致"
	@echo "  make excel            从 Git 真源 evidence.csv 导出带样式与下拉校验的 evidence.xlsx"
	@echo "  make sync-from-excel  将人工在 evidence.xlsx 中核实后的修改回写到 evidence.csv"
	@echo "  make validate         运行工作流门禁检查（允许草稿期存在 [EVIDENCE NEEDED]）"
	@echo "  make release-check    运行定稿发布门禁（任何 [EVIDENCE NEEDED] 均会报错阻断）"
	@echo "  make audit-bundle     生成隔离历史对话与 audit_log.md 的 Clean-Room 审查包"
	@echo "  make disclosure       根据 audit_log.md 生成投稿用中英文 AI 使用声明"
	@echo "  make word             通过 Pandoc 将 manuscript.md 导出为 build/manuscript.docx"
	@echo "  make pdf              通过 Pandoc 将 manuscript.md 导出为 build/manuscript.pdf"
	@echo "  make test             运行全套单元测试"
	@echo "  make clean            清理临时构建产物、审查包与缓存"
	@echo ""
	@echo "历史教研特化版命令（可通过 HISTORY_ROOT=/path/to/paper 指定目录）："
	@echo "  make freeze-history          冻结 HISTORY_ROOT 中的 protocol.md"
	@echo "  make excel-history           导出 HISTORY_ROOT/evidence.xlsx"
	@echo "  make sync-from-excel-history 从 HISTORY_ROOT/evidence.xlsx 回写 CSV"
	@echo "  make validate-history        运行 --profile history-edu 草稿门禁（含课名/GB7714/AI腔）"
	@echo "  make release-check-history   运行 --profile history-edu 定稿门禁"
	@echo "  make audit-bundle-history    生成双视角圆桌 Clean-Room 独立审查包"

freeze:
	$(PYTHON) scripts/protocol_lock.py freeze

verify-lock:
	$(PYTHON) scripts/protocol_lock.py verify

excel:
	$(PYTHON) scripts/sync_evidence_xlsx.py export

sync-from-excel:
	$(PYTHON) scripts/sync_evidence_xlsx.py import

validate:
	$(PYTHON) scripts/validate_workflow.py

release-check:
	$(PYTHON) scripts/validate_workflow.py --release

audit-bundle:
	$(PYTHON) scripts/build_audit_bundle.py

disclosure:
	$(PYTHON) scripts/export_ai_disclosure.py --output audit/ai_disclosure.md

freeze-history:
	$(PYTHON) scripts/protocol_lock.py --root $(HISTORY_ROOT) freeze

excel-history:
	$(PYTHON) scripts/sync_evidence_xlsx.py export --root $(HISTORY_ROOT)

sync-from-excel-history:
	$(PYTHON) scripts/sync_evidence_xlsx.py import --root $(HISTORY_ROOT)

validate-history:
	$(PYTHON) scripts/validate_workflow.py --profile history-edu --root $(HISTORY_ROOT)

release-check-history:
	$(PYTHON) scripts/validate_workflow.py --profile history-edu --root $(HISTORY_ROOT) --release

audit-bundle-history:
	$(PYTHON) scripts/build_audit_bundle.py --profile history-edu --root $(HISTORY_ROOT)

word:
	@command -v pandoc >/dev/null 2>&1 || { \
		echo "错误: 未检测到 pandoc。请先安装 pandoc 后再导出 Word 文档。"; \
		exit 1; \
	}
	@mkdir -p build
	pandoc manuscript.md -o build/manuscript.docx
	@echo "已导出 Word 文档: build/manuscript.docx"

pdf:
	@command -v pandoc >/dev/null 2>&1 || { \
		echo "错误: 未检测到 pandoc。请先安装 pandoc 及 PDF 引擎后重试。"; \
		exit 1; \
	}
	@mkdir -p build
	pandoc manuscript.md -o build/manuscript.pdf
	@echo "已导出 PDF 文档: build/manuscript.pdf"

test:
	$(PYTHON) -m unittest discover -s tests -v

clean:
	rm -rf audit/bundle audit/ai_disclosure.md build __pycache__ scripts/__pycache__ tests/__pycache__
	@echo "已清理临时审查包与缓存目录。"
