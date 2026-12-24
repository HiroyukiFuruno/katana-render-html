use crate::renderer::backends::html_css_rule::parse_declarations;
use crate::renderer::backends::html_dom_helpers::attribute_value;
use markup5ever_rcdom::{Handle, NodeData};
use std::collections::HashMap;
use std::rc::Rc;

pub(super) type Baselines = HashMap<usize, f64>;

const SVG: &str = "http://www.w3.org/2000/svg";
const HTML: &str = "http://www.w3.org/1999/xhtml";

pub(super) fn baselines(switch: &Handle) -> Option<Baselines> {
    let children = switch.children.borrow();
    let [foreign, text] = children.as_slice() else {
        return None;
    };
    let object = element(foreign, SVG, "foreignObject")?;
    let fallback = element(text, SVG, "text")?;
    if attr(&fallback, "text-anchor")? != "middle"
        || attr(&fallback, "style")
            .is_some_and(|style| parse_declarations(&style).iter().any(|d| d.name != "fill"))
    {
        return None;
    }
    let container = only_child(&object)?;
    let wrapper = only_child(&container)?;
    let content = only_child(&wrapper)?;
    let flex = style(&container)?;
    let label = style(&content)?;
    if flex.get("display")? != "flex"
        || !matches!(
            flex.get("align-items")?.as_str(),
            "center" | "unsafe center"
        )
        || label.get("display")? != "inline-block"
        || *label.get("font-size")? != attr(&fallback, "font-size")?
        || *label.get("font-family")? != attr(&fallback, "font-family")?
        || !matches!(style(&wrapper)?.get("font-size")?.as_str(), "0" | "0px")
    {
        return None;
    }
    let center = pixels(flex.get("padding-top")?)? + pixels(flex.get("height")?)? * 0.5;
    let size = pixels(label.get("font-size")?)?;
    let height = size * label.get("line-height")?.parse::<f64>().ok()?;
    let spans = fallback.children.borrow();
    let lines = content.children.borrow();
    let x = attr(&fallback, "x")?;
    if spans.len() < 2
        || attr(&fallback, "y")? != attr(spans.first()?, "y")?
        || lines.len() != 2 * spans.len() - 1
        || !lines
            .iter()
            .skip(1)
            .step_by(2)
            .all(|n| element(n, HTML, "br").is_some())
    {
        return None;
    }
    let mut positions = Vec::with_capacity(spans.len());
    for (span, line) in spans.iter().zip(lines.iter().step_by(2)) {
        let span = element(span, SVG, "tspan")?;
        if attr(&span, "x")? != x || leaf_text(&only_child(&span)?)? != leaf_text(line)? {
            return None;
        }
        positions.push(attr(&span, "y")?.parse::<f64>().ok()?);
    }
    let projected = centered_lines(center, height, &positions)?;
    Some(
        spans
            .iter()
            .zip(projected)
            .map(|(span, y)| (Rc::as_ptr(span) as usize, y))
            .collect(),
    )
}

fn centered_lines(center: f64, height: f64, positions: &[f64]) -> Option<Vec<f64>> {
    // 整数の等間隔で書き出された代替表示に限り、中央の行からフォントの上昇量を復元する。
    let first = *positions.first()?;
    if !center.is_finite()
        || !height.is_finite()
        || height < 1.0
        || first.fract() != 0.0
        || positions.windows(2).any(|p| p[1] - p[0] != height.round())
    {
        return None;
    }
    let midpoint = (first + *positions.last()?) * 0.5;
    // CSSの行高は1/64px単位で保持し、各行の描画時にだけローカル座標を丸める。
    let step = (height * 64.0).floor() / 64.0;
    let ascent = (midpoint - center + step * 0.5).round();
    if !(0.0..=step).contains(&ascent) {
        return None;
    }
    let top = center - step * positions.len() as f64 * 0.5;
    positions
        .iter()
        .enumerate()
        .map(|(i, old)| {
            let baseline = top + ascent + i as f64 * step;
            ((baseline - old).abs() < 1.0).then_some(baseline.round())
        })
        .collect()
}

fn element(node: &Handle, ns: &str, local: &str) -> Option<Handle> {
    let NodeData::Element { name, attrs, .. } = &node.data else {
        return None;
    };
    if name.ns.as_str() != ns
        || name.local.as_str() != local
        || attrs.borrow().iter().any(|a| {
            matches!(
                a.name.local.as_str(),
                "transform" | "dx" | "dy" | "rotate" | "systemLanguage" | "requiredExtensions"
            ) || (local == "tspan" && !matches!(a.name.local.as_str(), "x" | "y"))
        })
    {
        return None;
    }
    Some(node.clone())
}

fn attr(node: &Handle, name: &str) -> Option<String> {
    let NodeData::Element { attrs, .. } = &node.data else {
        return None;
    };
    attribute_value(&attrs.borrow(), name).map(str::to_owned)
}

fn style(node: &Handle) -> Option<HashMap<String, String>> {
    let div = element(node, HTML, "div")?;
    let mut result = HashMap::new();
    for d in parse_declarations(&attr(&div, "style")?) {
        if matches!(
            d.name.as_str(),
            "transform"
                | "translate"
                | "rotate"
                | "writing-mode"
                | "position"
                | "vertical-align"
                | "flex-direction"
        ) || result.insert(d.name, d.value).is_some()
        {
            return None;
        }
    }
    Some(result)
}

fn only_child(node: &Handle) -> Option<Handle> {
    let children = node.children.borrow();
    let [child] = children.as_slice() else {
        return None;
    };
    Some(child.clone())
}

fn leaf_text(node: &Handle) -> Option<String> {
    let NodeData::Text { contents } = &node.data else {
        return None;
    };
    Some(contents.borrow().to_string())
}

fn pixels(value: &str) -> Option<f64> {
    value.strip_suffix("px")?.parse().ok()
}
