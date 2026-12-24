use super::*;

pub(super) fn rect_y_for_fill(svg: &str, fill: &str) -> TestResult<f32> {
    rect_attribute_for_fill(svg, fill, "y")
}

pub(super) fn rect_width_for_fill(svg: &str, fill: &str) -> TestResult<f32> {
    rect_attribute_for_fill(svg, fill, "width")
}

pub(super) fn rect_height_for_fill(svg: &str, fill: &str) -> TestResult<f32> {
    rect_attribute_for_fill(svg, fill, "height")
}

pub(super) fn colored_card_dimensions(svg: &str) -> TestResult<([f32; 3], [f32; 3])> {
    let fills = ["#ef4444", "#35a853", "#2457d6"];
    let widths = fills
        .map(|fill| rect_width_for_fill(svg, fill))
        .into_iter()
        .collect::<Result<Vec<_>, _>>()?;
    let heights = fills
        .map(|fill| rect_height_for_fill(svg, fill))
        .into_iter()
        .collect::<Result<Vec<_>, _>>()?;
    Ok((
        widths
            .try_into()
            .map_err(|_| "expected three card widths".to_string())?,
        heights
            .try_into()
            .map_err(|_| "expected three card heights".to_string())?,
    ))
}

fn rect_attribute_for_fill(svg: &str, fill: &str, attribute: &str) -> TestResult<f32> {
    let marker = format!(r#" fill="{fill}""#);
    let marker_start = svg
        .find(&marker)
        .ok_or_else(|| format!("missing fill {fill}: {svg}"))?;
    let rect_start = svg[..marker_start]
        .rfind("<rect ")
        .ok_or_else(|| format!("missing rect for {fill}: {svg}"))?;
    let element = &svg[rect_start..marker_start];
    let attribute_marker = format!(r#" {attribute}=""#);
    let value_start = element
        .find(&attribute_marker)
        .ok_or_else(|| format!("missing {attribute} for {fill}: {element}"))?
        + attribute_marker.len();
    let value_end = element[value_start..]
        .find('"')
        .ok_or_else(|| format!("unterminated {attribute} for {fill}: {element}"))?
        + value_start;
    element[value_start..value_end]
        .parse::<f32>()
        .map_err(to_string)
}

pub(super) fn text_baseline_for(svg: &str, text: &str) -> TestResult<f32> {
    text_attribute_for(svg, text, "y")
}

pub(super) fn text_x_for(svg: &str, text: &str) -> TestResult<f32> {
    text_attribute_for(svg, text, "x")
}

fn text_attribute_for(svg: &str, text: &str, attribute: &str) -> TestResult<f32> {
    let marker = format!(">{text}</text>");
    let marker_start = svg
        .find(&marker)
        .ok_or_else(|| format!("missing text marker {marker}: {svg}"))?;
    let text_start = svg[..marker_start]
        .rfind("<text ")
        .ok_or_else(|| format!("missing text element for {text}: {svg}"))?;
    let element = &svg[text_start..marker_start];
    let attribute_marker = format!(r#" {attribute}=""#);
    let value_start = element
        .find(&attribute_marker)
        .ok_or_else(|| format!("missing {attribute} attribute for {text}: {element}"))?
        + attribute_marker.len();
    let value_end = element[value_start..]
        .find('"')
        .ok_or_else(|| format!("unterminated {attribute} attribute for {text}: {element}"))?
        + value_start;
    element[value_start..value_end]
        .parse::<f32>()
        .map_err(to_string)
}

pub(super) fn svg_text_contents(svg: &str) -> Vec<String> {
    let mut remaining = svg;
    let mut contents = Vec::new();
    while let Some(text_start) = remaining.find("<text ") {
        remaining = &remaining[text_start..];
        let Some(content_start) = remaining.find('>') else {
            break;
        };
        let Some(content_end) = remaining.find("</text>") else {
            break;
        };
        let mut content = String::new();
        let mut inside_tag = false;
        for character in remaining[content_start + 1..content_end].chars() {
            match character {
                '<' => inside_tag = true,
                '>' => inside_tag = false,
                value if !inside_tag => content.push(value),
                _ => {}
            }
        }
        contents.push(content);
        remaining = &remaining[content_end + "</text>".len()..];
    }
    contents
}
