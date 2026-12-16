"""既存のHTML検証は共通repoの実行ファイル固定を使う。"""

from shared_native_process import frozen_binary

file_identity = frozen_binary.file_identity
freeze_binary = frozen_binary.freeze_binary
