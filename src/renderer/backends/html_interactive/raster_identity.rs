use super::types::LayoutResult;
use crate::markdown::svg_rasterize::GeneratedHtmlTextProvenance;
use sha2::{Digest, Sha256};

// 同じSVGでも、HTMLが生成した文字と文書由来の文字は描画経路が異なる。
#[derive(Default)]
pub(super) struct GeneratedText {
    provenance: GeneratedHtmlTextProvenance,
    fingerprint: Sha256,
}

impl GeneratedText {
    pub(super) fn record(&mut self, markup: String) -> String {
        append(&mut self.fingerprint, &markup);
        self.provenance.record(markup)
    }

    pub(super) fn provenance(&self) -> &GeneratedHtmlTextProvenance {
        &self.provenance
    }
}

#[derive(Debug, PartialEq, Eq)]
pub(super) struct RasterIdentity {
    digest: [u8; 32],
    bytes: usize,
}

impl RasterIdentity {
    pub(super) fn capture(layout: &LayoutResult, bytes: usize) -> Option<Self> {
        // 参照先の画像は同じURLでも内容が変わり得る。
        if layout.svg.contains("href") {
            return None;
        }
        let mut hash = Sha256::new();
        append(&mut hash, &layout.svg);
        hash.update(
            layout
                .generated_html_text_provenance
                .fingerprint
                .clone()
                .finalize(),
        );
        for clip in &layout.generated_clip_provenance.clips {
            append(&mut hash, &clip.id);
            append(&mut hash, &clip.shape);
        }
        Some(Self {
            digest: hash.finalize().into(),
            bytes,
        })
    }
}

fn append(state: &mut Sha256, value: &str) {
    state.update(value.len().to_le_bytes());
    state.update(value.as_bytes());
}
