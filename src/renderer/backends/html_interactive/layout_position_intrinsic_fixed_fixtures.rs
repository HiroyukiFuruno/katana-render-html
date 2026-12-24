pub(super) const TRANSFORMED_FIXED_DOCUMENT: &str = r#"<style>
html, body { margin: 0; font-family: 'Times New Roman'; }
#spacer { height: 150px; }
#translated { transform: translateX(0); width: 200px; height: 100px; }
#target { position: fixed; right: 10px; bottom: 10px; height: 20px; background: #123456; }
#tail { height: 300px; }
</style><div id=spacer></div><div id=translated><div id=target>long word</div></div><div id=tail></div>"#;

pub(super) const PERCENT_TRANSFORMED_FIXED_DOCUMENT: &str = r#"<style>
html, body { margin: 0; font-family: 'Times New Roman'; }
#spacer { height: 150px; }
#translated { transform: translateX(0); width: 200px; height: 100px; }
#target { position: fixed; right: 10%; bottom: 10%; height: 20px; margin: 5%; padding: 5%; background: #123456; }
#tail { height: 300px; }
</style><div id=spacer></div><div id=translated><div id=target>long word</div></div><div id=tail></div>"#;

pub(super) const OPPOSING_INSET_TRANSFORMED_FIXED_DOCUMENT: &str = r#"<style>
html, body { margin: 0; font-family: 'Times New Roman'; }
#spacer { height: 150px; }
#translated { transform: translateX(0); width: 200px; height: 100px; }
#target { position: fixed; left: 20px; right: 10%; top: 10px; bottom: 20%; padding: 5%; background: #123456; }
#tail { height: 300px; }
</style><div id=spacer></div><div id=translated><div id=target>long word</div></div><div id=tail></div>"#;
