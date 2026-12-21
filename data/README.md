# 数据约定

原始文件放 raw/，处理后的文件放 processed/，两者默认忽略。记录来源、版本、许可和拆分种子。问题记录拟用 JSONL，含 id、language、question、answers、answerable、evidence_ids、split、source。证据文本单独按文档 ID 存储。检索器只能读取问题与公开语料。
