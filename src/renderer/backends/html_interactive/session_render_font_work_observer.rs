use super::HtmlDocumentNode;
use crate::markdown::svg_rasterize::SvgRasterizeOps;
use crate::renderer::backends::html_browser::{HtmlBrowserFrame, HtmlBrowserSource};
use sha2::{Digest, Sha256};

fn bytes(hash: &mut Sha256, value: &[u8]) {
    hash.update((value.len() as u64).to_le_bytes());
    hash.update(value);
}

fn nodes(hash: &mut Sha256, values: &[HtmlDocumentNode]) {
    hash.update((values.len() as u64).to_le_bytes());
    for node in values {
        node_digest(hash, node);
    }
}

fn node_digest(hash: &mut Sha256, node: &HtmlDocumentNode) {
    match node {
        HtmlDocumentNode::Text(text) => {
            bytes(hash, b"text");
            bytes(hash, text.as_bytes());
        }
        HtmlDocumentNode::Element {
            node_id,
            tag,
            attributes,
            children,
        } => {
            bytes(hash, b"element");
            hash.update(node_id.to_le_bytes());
            bytes(hash, tag.as_bytes());
            hash.update((attributes.len() as u64).to_le_bytes());
            for (name, value) in attributes {
                bytes(hash, name.as_bytes());
                bytes(hash, value.as_bytes());
            }
            nodes(hash, children);
        }
    }
}

pub(super) fn projection(
    values: &[HtmlDocumentNode],
    session: &super::super::session::HtmlInteractiveSession,
    generation: u64,
) {
    if !SvgRasterizeOps::font_work_enabled() {
        return;
    }
    let mut digest = Sha256::new();
    nodes(&mut digest, values);
    SvgRasterizeOps::observe_font_work(
        "dom",
        serde_json::json!({
            "nodeSha256": digest.finalize().to_vec(), "generation": generation,
            "sourceSha256": Sha256::digest(session.source.raw_html.as_bytes()).to_vec(),
            "sourceBytes": session.source.raw_html.len(), "origin": session.source.origin.as_str(),
            "viewport": session.viewport, "scrollYBits": session.scroll_geometry.scroll_y.to_bits(),
        }),
    );
}

pub(in crate::renderer::backends::html_interactive) fn frame(
    frame: Option<&HtmlBrowserFrame>,
    source: &HtmlBrowserSource,
) {
    if !SvgRasterizeOps::font_work_enabled() {
        return;
    }
    if let Some(frame) = frame {
        SvgRasterizeOps::observe_font_work(
            "frame",
            serde_json::json!({
                "generation": frame.generation, "origin": frame.origin.as_str(),
                "viewport": frame.viewport, "scrollYBits": frame.scroll_y.to_bits(),
                "contentHeightBits": frame.content_height.to_bits(), "rgbaBytes": frame.pixels.len(),
                "pixelSha256": Sha256::digest(&frame.pixels).to_vec(),
                "sourceSha256": Sha256::digest(source.raw_html.as_bytes()).to_vec(),
            }),
        );
    }
}

#[cfg(test)]
mod tests {
    use super::{HtmlBrowserSource, frame};
    use katana_svg_engine::markdown::svg_rasterize::FontRasterObservationScope as Scope;

    #[test]
    fn enabled_observer_does_not_record_an_absent_frame() -> Result<(), String> {
        let source = HtmlBrowserSource::new("<p>ready</p>", "https://example.test/")
            .map_err(|error| error.to_string())?;
        let observer = Scope::enter();
        let before = observer.snapshot();
        frame(None, &source);
        let after = observer.snapshot();
        assert_eq!(after.events(), before.events());
        assert_eq!(after.operation_counters(), before.operation_counters());
        Ok(())
    }
}
