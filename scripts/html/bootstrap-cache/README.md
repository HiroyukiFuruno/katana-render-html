# macOS arm64のDOM初期化キャッシュ

この開発用ツールはHTMLの通常ビルドから独立している。実行時は同梱DOMソースのSHA-256とV8互換タグを照合し、互換タグが違う環境では既存のコンパイル経路を使う。

生成対象は `src/renderer/backends/html_runtime/dom_bootstrap.js`。実行環境と同じV8の検証済みarm64アーカイブを使用し、`RUSTY_V8_ARCHIVE` と `RUSTY_V8_ARCHIVE_SHA256` にその実体とSHA-256を指定する。HTMLリポジトリのルートから以下を実行する。

```bash
just --command cargo run --locked --release --manifest-path scripts/html/bootstrap-cache/Cargo.toml -- \
  src/renderer/backends/html_runtime/dom_bootstrap.js dom_bootstrap.generated.cache
```

出力は既存ファイルを上書きしない。バイト列は4バイトのlittle-endian互換タグと、続く固定スクリプトのコードキャッシュ。生成結果は既存V8で受理されること、画像・操作・時間・保持メモリを確認してから差し替える。

未使用の関数まで復元する負担を減らすため、V8標準の遅延コンパイルを許可する。差し替え後はmacOS arm64で `bundled_dom_cache_is_accepted_by_the_runtime` を実行し、通常コンパイルへの切り替えで不一致を見逃さないようにする。

- 生成環境はV8 152.2.0、Rust 1.100.1
- ソースのSHA-256 `2027154175f59e7619495b1451876abce774d758d4e57aef0c6e2c1d93c2f82b`
- 同梱キャッシュのSHA-256 `a223388b530e6886b0df6f6e8d2e753c0b9b8781f1b51b13a710baebe8a09e71`
