pub(super) const CONTENT_BOX_MIN_HEIGHT_DOCUMENT: &str = r#"<style>
html, body { margin: 0; }
#parent { position: relative; width: 200px; height: 100px; padding: 10px; }
#target { position: absolute; left: 10px; right: 10px; top: 10px; bottom: 10px; padding: 5%; min-height: 100px; overflow: hidden; background: #123456; }
#child { height: 180px; background: #abcdef; }
</style><div id=parent><div id=target><div id=child></div></div></div>"#;

pub(super) const BORDER_BOX_MAX_HEIGHT_DOCUMENT: &str = r#"<style>
html, body { margin: 0; }
#parent { position: relative; width: 200px; height: 100px; padding: 10px; }
#target { position: absolute; left: 10px; right: 10px; top: 10px; bottom: 10px; box-sizing: border-box; padding: 5%; max-height: 60px; overflow: hidden; background: #123456; }
#child { height: 180px; background: #abcdef; }
</style><div id=parent><div id=target><div id=child></div></div></div>"#;

pub(super) const MAX_HEIGHT_NONE_PERCENT_INSET_DOCUMENT: &str = r#"<style>
html, body { margin: 0; font-family: 'Times New Roman'; }
#parent { position: relative; width: 200px; height: 100px; padding: 10px; }
#target { position: absolute; left: 10%; right: 20%; top: 10px; bottom: 10px; padding: 5%; max-height: 50%; max-height: none; background: #123456; }
</style><div id=parent><div id=target>long word</div></div>"#;

pub(super) const AUTO_HEIGHT_BLOCK_LIMIT_DOCUMENT: &str = r#"<style>
html, body { margin: 0; font-family: 'Times New Roman'; }
#parent { position: relative; width: 200px; height: 140px; }
#target { position: absolute; right: 10px; top: 10px; padding: 5%; min-height: 80px; max-height: 80px; overflow: hidden; background: #123456; }
</style><div id=parent><div id=target>long word</div></div>"#;
