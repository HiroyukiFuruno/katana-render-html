use super::*;

#[test]
fn typed_box_model_overflow_and_typography_reach_layout_and_paint() -> TestResult {
    let mut session = start(BOX_MODEL_DOCUMENT)?;
    let layout = session.layout().map_err(to_string)?;
    assert_box_model_svg(&layout.svg)?;
    Ok(())
}

const BOX_MODEL_DOCUMENT: &str = r#"<style>
html, body { margin: 0; }
.content-box { box-sizing: content-box; width: 100px; height: 20px; padding: 10px; border: 2px solid #123456; background: #abcdef; }
.border-box { box-sizing: border-box; width: 100px; height: 40px; padding: 10px; border: 2px solid #654321; border-radius: 6px; overflow: hidden; background: #fedcba; font-family: Inter, sans-serif; font-style: italic; text-align: center; letter-spacing: 2px; }
.overflowing { height: 100px; background: #ef4444; }
</style>
<div class=content-box></div>
<div class=border-box>Hi<div class=overflowing>Clipped</div></div>"#;

fn assert_box_model_svg(svg: &str) -> TestResult {
    assert!(svg.contains(r##"<rect x="0" y="0" width="124" height="44" fill="#abcdef"/>"##));
    assert!(svg.contains(
        r##"<rect x="0" y="44" width="100" height="40" rx="6" ry="6" fill="#fedcba"/>"##
    ));
    for expected in [
        r#"<clipPath id="krr-clip-0">"#,
        r#"<rect x="2" y="46" width="96" height="36" rx="4" ry="4"/>"#,
        r#"font-style="italic""#,
        r#"letter-spacing="2""#,
    ] {
        assert!(svg.contains(expected), "{svg}");
    }
    // 字間を指定した文字列は、字形を引き伸ばして二重に加算しない。
    assert!(
        !svg.contains("lengthAdjust=") && !svg.contains("textLength="),
        "{svg}"
    );
    assert_box_model_font_family(svg)?;
    Ok(())
}

fn assert_box_model_font_family(svg: &str) -> TestResult {
    let stack = "Inter, sans-serif";
    let family = crate::markdown::svg_rasterize::SvgRasterizeOps::resolve_html_font_family(
        Some(stack),
        None,
    );
    let font_runs = crate::markdown::svg_rasterize::SvgRasterizeOps::html_text_font_runs(
        "Clipped",
        family.as_deref().unwrap_or(stack),
        crate::renderer::backends::html_interactive::constants::FONT_WEIGHT_NORMAL,
        true,
    )
    .ok_or_else(|| "box-model font stack did not resolve to a system face".to_string())?;
    let resolved_family = font_runs
        .first()
        .map(|(family, _)| family)
        .ok_or_else(|| "box-model font resolver returned no runs".to_string())?;
    let root = xmltree::Element::parse(svg.as_bytes()).map_err(to_string)?;
    let expected_family = format!("\"{resolved_family}\"");
    assert!(
        xml_element_has_attribute_value(&root, "font-family", &expected_family),
        "{svg}"
    );
    Ok(())
}

fn xml_element_has_attribute_value(
    element: &xmltree::Element,
    attribute: &str,
    expected: &str,
) -> bool {
    if element
        .attributes
        .get(attribute)
        .is_some_and(|value| value == expected)
    {
        return true;
    }
    element.children.iter().any(|child| {
        if let xmltree::XMLNode::Element(element) = child {
            xml_element_has_attribute_value(element, attribute, expected)
        } else {
            false
        }
    })
}
