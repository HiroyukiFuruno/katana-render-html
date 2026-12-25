# katana-render-html

HTML rendering and browser session engine for KatanA Render Runtime. This repository owns HTML layout, rendering, browser session behavior, and their fixtures.

The native CI runs the renderer's tests on Linux x64, Windows x64, and macOS arm64. The existing visual scores, timing and memory acceptance checks are tracked in the [HTML migration issue](https://github.com/yukiyukiyukihiro/katana-render-html/issues/1).

Run `just update` to refresh Rust, Node.js and the renderer and measurement dependencies. See the [dependency update and regression procedure](docs/performance/html-performance-frozen-reference.md#依存更新と差分の扱い).
