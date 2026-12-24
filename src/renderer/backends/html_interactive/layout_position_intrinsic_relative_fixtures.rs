pub(super) const PADDED_ABSOLUTE_DOCUMENT: &str = r#"<style>
html, body { margin: 0; font-family: 'Times New Roman'; }
#parent { position: relative; width: 200px; height: 100px; padding: 10px; }
#target { position: absolute; right: 10px; bottom: 10px; line-height: 16px; background: #123456; }
</style><div id=parent><div id=target>long word</div></div>"#;

pub(super) const PERCENT_ABSOLUTE_DOCUMENT: &str = r#"<style>
html, body { margin: 0; font-family: 'Times New Roman'; }
#parent { position: relative; width: 200px; height: 100px; padding: 10px; }
#target { position: absolute; left: 10%; top: 10%; margin: 5%; padding: 5%; line-height: 16px; background: #123456; }
</style><div id=parent><div id=target>long word</div></div>"#;

pub(super) const BORDER_BOX_PERCENT_ABSOLUTE_DOCUMENT: &str = r#"<style>
html, body { margin: 0; font-family: 'Times New Roman'; }
#parent { position: relative; width: 200px; height: 100px; padding: 10px; }
#target { position: absolute; right: 10%; bottom: 10%; box-sizing: border-box; margin: 5%; padding: 5%; border: 4px solid #123456; line-height: 16px; background: #123456; }
</style><div id=parent><div id=target>long word</div></div>"#;

pub(super) const OPPOSING_PERCENT_ABSOLUTE_DOCUMENT: &str = r#"<style>
html, body { margin: 0; font-family: 'Times New Roman'; }
#parent { position: relative; width: 200px; height: 100px; padding: 10px; }
#target { position: absolute; left: 10%; right: 20%; top: 10%; bottom: 20%; padding: 5%; background: #123456; }
</style><div id=parent><div id=target>long word</div></div>"#;
