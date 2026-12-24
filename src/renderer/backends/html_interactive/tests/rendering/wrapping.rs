use super::svg_helpers::text_baseline_for;
use super::*;

#[test]
fn styled_inline_text_can_fragment_across_browser_line_boundaries() -> TestResult {
    let mut session = start_with_viewport(
        r#"<main style='width:220px;font-family:"Noto Sans JP","Hiragino Kaku Gothic ProN","Hiragino Sans","Yu Gothic",Meiryo,system-ui,sans-serif;font-size:19px;line-height:1.65;font-feature-settings:"palt" 1'>分類 ON で候補を表示できることを確認したのち、分類 OFF で同じ資料を開くと <em style="color:#2c4ac6;font-style:normal;font-weight:600">Local Index が分類候補の表示を停止</em> する様子を確認する（架空資料の分類操作例）</main>"#,
        1230,
        867,
    )?;
    let layout = session.layout().map_err(to_string)?;
    let emphasized = text_fragments_for_fill(&layout.svg, "#2c4ac6")?;

    assert!(emphasized.len() >= 2, "{}", layout.svg);
    let expected = "Local Index が分類候補の表示を停止";
    assert_wrapped_text_fragments(&emphasized, expected)
}

fn assert_wrapped_text_fragments(emphasized: &[TextFragment], expected: &str) -> TestResult {
    assert!(
        emphasized
            .windows(2)
            .any(|pair| pair[0].baseline < pair[1].baseline)
    );
    let mut remaining = expected;
    for (index, part) in emphasized.iter().enumerate() {
        // 改行位置でのみ、SVGから省かれた元の空白を許容する。
        if index > 0
            && emphasized[index - 1].baseline < part.baseline
            && !part.text.starts_with(' ')
        {
            remaining = remaining.strip_prefix(' ').unwrap_or(remaining);
        }
        remaining = remaining
            .strip_prefix(part.text.as_str())
            .ok_or_else(|| format!("unexpected text fragments: {emphasized:?}"))?;
    }
    assert!(
        remaining.is_empty(),
        "unexpected text fragments: {emphasized:?}"
    );
    Ok(())
}

#[test]
fn long_text_after_inline_code_uses_the_remaining_line_before_wrapping() -> TestResult {
    let mut session = start(
        r#"<main style="width:180px"><code style="font-family:monospace">/d sdd</code> next remaining words</main>"#,
    )?;
    let layout = session.layout().map_err(to_string)?;
    let code_y = text_baseline_for(&layout.svg, "/d sdd")?;
    let first_text_y = text_baseline_for(&layout.svg, "next remaining")?;
    let wrapped_text_y = text_baseline_for(&layout.svg, "words")?;

    assert_eq!(first_text_y, code_y, "{}", layout.svg);
    assert!(wrapped_text_y > first_text_y, "{}", layout.svg);
    Ok(())
}

#[derive(Debug)]
struct TextFragment {
    text: String,
    baseline: f32,
}

fn text_fragments_for_fill(svg: &str, fill: &str) -> TestResult<Vec<TextFragment>> {
    let root = xmltree::Element::parse(svg.as_bytes()).map_err(|error| error.to_string())?;
    let mut fragments = Vec::new();
    collect_text_fragments_for_fill(&root, fill, &mut fragments)?;
    Ok(fragments)
}

fn collect_text_fragments_for_fill(
    element: &xmltree::Element,
    fill: &str,
    fragments: &mut Vec<TextFragment>,
) -> TestResult {
    if element.name == "text"
        && element
            .attributes
            .get("fill")
            .is_some_and(|value| value == fill)
    {
        let text = text_content(element);
        if text.is_empty() {
            return Err(format!("text element with fill {fill} has no content"));
        }
        let baseline = element
            .attributes
            .get("y")
            .ok_or("text fragment is missing its baseline")?
            .parse::<f32>()
            .map_err(to_string)?;
        fragments.push(TextFragment { text, baseline });
    }
    for child in &element.children {
        if let xmltree::XMLNode::Element(child) = child {
            collect_text_fragments_for_fill(child, fill, fragments)?;
        }
    }
    Ok(())
}

fn text_content(element: &xmltree::Element) -> String {
    element
        .children
        .iter()
        .map(|child| match child {
            xmltree::XMLNode::Element(child) => text_content(child),
            xmltree::XMLNode::Text(text) | xmltree::XMLNode::CData(text) => text.clone(),
            _ => String::new(),
        })
        .collect()
}
