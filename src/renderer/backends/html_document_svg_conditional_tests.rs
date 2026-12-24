use super::quoted_style_tests::with_projected_markup;

#[test]
fn embedded_svg_keeps_only_current_conditions_on_switch_children() -> Result<(), String> {
    let input = r#"<svg width="90" height="30" requiredFeatures="unsupported">
        <switch>
            <g requiredFeatures="unsupported"><rect width="60" height="20"/></g>
            <g systemLanguage="ja" requiredExtensions="example"><text>alternate</text></g>
        </switch>
        <foreignObject><div requiredFeatures="html">payload</div></foreignObject>
    </svg>"#;
    with_projected_markup(input, |markup| {
        assert!(!markup.contains("unsupported"));
        assert!(markup.contains(r#"requiredExtensions="example""#));
        assert!(markup.contains(r#"systemLanguage="ja""#));
        assert!(markup.contains("alternate"));
        assert!(markup.contains(r#"requiredfeatures="html""#));
        Ok(())
    })
}

fn centered_label() -> &'static str {
    r#"<svg width="90" height="80"><switch><foreignObject width="100%" height="100%"><div style="display:flex;align-items:unsafe center; height:1px;padding-top:35px"><div style="font-size:0"><div style="display:inline-block;font-size:12px;font-family:Helvetica;line-height:1.2">A &amp; B<br>C</div></div></div></foreignObject><text x="45" y="32" text-anchor="middle" font-family="Helvetica" font-size="12px"><tspan x="45" y="32">A &amp; B</tspan><tspan x="45" y="46">C</tspan></text></switch></svg>"#
}

#[test]
fn centered_flex_label_rounds_after_accumulating_fractional_leading() -> Result<(), String> {
    with_projected_markup(centered_label(), |markup| {
        assert!(markup.contains(r#"<tspan x="45" y="32">A &amp; B</tspan>"#));
        assert!(markup.contains(r#"<tspan x="45" y="47">C</tspan>"#));
        Ok(())
    })
}

#[test]
fn unsupported_flex_label_preserves_author_coordinates() -> Result<(), String> {
    [
        ("<switch>", "<switch><!-- layout -->"),
        ("<tspan ", "label<tspan "),
        ("middle", "start"),
        ("35px", "2em"),
        ("1.2", "NaN"),
        ("1.2", "-1"),
        ("1.2", "1.5"),
        ("1.2", "1.2;line-height:1.1"),
        ("font-size:12px", "font-size:1em"),
        ("<br>", "<span>extra</span>"),
        ("<br>", "<br><span>C</span>"),
        ("<text ", "<text style=\"transform:translateY(1px)\" "),
        ("<text ", "<text systemLanguage=\"fr\" "),
        ("<text ", "<text rotate=\"2\" "),
        ("<foreignObject ", "<foreignObject dx=\"1\" "),
        ("<foreignObject ", "<foreignObject systemLanguage=\"en\" "),
        ("<tspan ", "<tspan font-size=\"20px\" "),
        (
            "<div style=\"font-size:0\">",
            "<div style=\"font-size:0\"><!--layout-->",
        ),
        (
            "<div style=\"font-size:0\">",
            "<div style=\"font-size:0\">wrong",
        ),
        ("y=\"32\"", "y=\"32.5\""),
        ("A &amp; B<br>", "<em>A</em><br>"),
        ("A &amp; B<br>", "different<br>"),
        ("unsafe center", "start"),
        ("1.2", "normal"),
        ("<tspan", "<tspan dy=\"2\""),
        ("<br>", "<br><br>"),
        (
            "<foreignObject",
            "<foreignObject requiredExtensions=\"unsupported\"",
        ),
        ("padding-top:35px", "padding-top:55px"),
        ("<text x=\"45\"", "<text x=\"41\""),
        (
            "<div style=\"display:flex",
            "<div style=\"transform:translateY(2px);display:flex",
        ),
    ]
    .into_iter()
    .try_for_each(|(from, to)| {
        let input = centered_label().replace(from, to);
        assert_ne!(input, centered_label());
        with_projected_markup(&input, |markup| {
            assert!(markup.contains(r#"y="46">C</tspan>"#), "{from}");
            Ok(())
        })
    })
}

#[test]
fn plain_text_in_the_first_switch_branch_does_not_move_the_fallback() -> Result<(), String> {
    let (_, fallback) = centered_label()
        .split_once("</foreignObject>")
        .ok_or("missing label")?;
    let input = format!(r#"<svg width="90" height="80"><switch>plain{fallback}"#);
    with_projected_markup(&input, |markup| {
        assert!(markup.contains(r#"y="46">C</tspan>"#));
        Ok(())
    })
}

#[test]
fn three_line_label_uses_line_box_centers_before_scaling() -> Result<(), String> {
    let input = centered_label()
        .replace("A &amp; B<br>C", "A &amp; B<br>C<br>D")
        .replace("y=\"32\"", "y=\"25\"")
        .replace(
            "y=\"46\">C</tspan>",
            r#"y="39">C</tspan><tspan x="45" y="53">D</tspan>"#,
        );
    with_projected_markup(&input, |markup| {
        assert!(markup.contains(r#"y="25">A &amp; B</tspan>"#));
        assert!(markup.contains(r#"y="39">C</tspan>"#));
        assert!(markup.contains(r#"y="54">D</tspan>"#));
        Ok(())
    })
}
