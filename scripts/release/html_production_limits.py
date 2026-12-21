from __future__ import annotations

MAX_WORKER_ATTEMPTS = 3
MAX_WORKER_LOAD = 0.25
# 作業上限は新規worker起動だけを制限し、終了コンテキスト保存用の外側余裕は残す。
BATCH_WORK_BUDGET_SECONDS = 1_200.0
