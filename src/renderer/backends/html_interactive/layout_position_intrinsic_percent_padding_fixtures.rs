pub(super) fn flow_document(
    display: &str,
    padding: &str,
    target_height: &str,
    overflow: &str,
) -> String {
    format!(
        r#"<style>
html, body {{ margin: 0; }}
#parent {{ position: relative; display: {display}; width: 200px; padding: {padding}; border: 4px solid #000; {overflow} }}
#target {{ position: absolute; left: 0; right: 200px; top: 50%; height: {target_height}; background: #123456; }}
#flow {{ height: 70px; }}
</style><div id=parent><div id=target></div><div id=flow></div>"#
    )
}

pub(super) fn transformed_fixed_document() -> &'static str {
    r#"<style>
html, body { margin: 0; font-family: 'Times New Roman'; }
#spacer { height: 100px; }
#parent { transform: translateX(0); width: 200px; padding: 10% 5%; border: 4px solid #000; }
#target { position: fixed; right: 0; top: 0; height: 20px; background: #123456; }
#flow { height: 70px; }
#after { height: 300px; }
</style><div id=spacer></div><div id=parent><div id=target>long word</div><div id=flow></div></div><div id=after></div>"#
}

pub(super) fn flow_item_document(display: &str) -> String {
    let tracks = if display == "grid" {
        "grid-template-columns: 150px 150px;"
    } else {
        ""
    };
    format!(
        r#"<style>
html, body {{ margin: 0; }}
#parent {{ display: {display}; width: 300px; {tracks} }}
#target {{ position: relative; width: 100px; height: 20px; padding: 10%; background: #123456; }}
#inner {{ height: 10px; background: #fff; }}
</style><div id=parent><div id=target><div id=inner></div></div></div>"#
    )
}

pub(super) fn out_of_flow_document(display: &str) -> String {
    format!(
        r#"<style>
html, body {{ margin: 0; }}
#parent {{ position: relative; display: {display}; width: 200px; padding: 10px; border: 4px solid #000; }}
#target {{ position: absolute; left: 0; top: 0; width: 40px; height: 200px; background: #123456; }}
#flow {{ height: 70px; background: #fff; }}
</style><div id=parent><div id=target></div><div id=flow></div>"#
    )
}

pub(super) fn mixed_padding_box_sizing_document() -> &'static str {
    r#"<style>
html, body { margin: 0; }
.flex { display: flex; width: 300px; }
.grid { display: grid; width: 300px; grid-template-columns: 150px 150px; }
.content, .border {
  width: 100px; height: 20px; padding: 10% 8px 5% 6px;
  padding-left: 12px; padding: invalid; border: 2px solid #000;
}
.content { box-sizing: content-box; }
.border { box-sizing: border-box; }
</style><div class=flex><div class=content id=flex-content></div><div class=border id=flex-border></div></div><div class=grid><div class=content id=grid-content></div><div class=border id=grid-border></div></div>"#
}
