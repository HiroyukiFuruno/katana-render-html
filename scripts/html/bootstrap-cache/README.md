# macOS arm64のDOM初期化キャッシュ

この開発用ツールはHTMLの通常ビルドから独立している。実行時は同梱DOMソースのSHA-256とV8互換タグを照合し、互換タグが違う環境では既存のコンパイル経路を使う。

生成対象は `src/renderer/backends/html_runtime/dom_bootstrap.js`。V8 152.2.0の検証済みarm64アーカイブを使用し、`RUSTY_V8_ARCHIVE` と `RUSTY_V8_ARCHIVE_SHA256` にその実体とSHA-256を指定する。Rust 1.100.1で、HTMLリポジトリのルートから以下を実行する。

```bash
cargo +1.100.1 run --locked --release --manifest-path scripts/html/bootstrap-cache/Cargo.toml -- \
  src/renderer/backends/html_runtime/dom_bootstrap.js dom_bootstrap.generated.cache
```

出力は既存ファイルを上書きしない。バイト列は4バイトのlittle-endian互換タグと、続く固定スクリプトのコードキャッシュ。生成結果は既存V8で受理されること、画像・操作・時間・保持メモリを確認してから差し替える。

- ソースのSHA-256 `2027154175f59e7619495b1451876abce774d758d4e57aef0c6e2c1d93c2f82b`
- 同梱キャッシュのSHA-256 `95b74b77a2583d94d34f0bd70dd8fc58c2d309adcc5499eea0ff1a12c1b138df`
