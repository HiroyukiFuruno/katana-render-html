use super::super::layout_paint_order::{PaintClip, PaintFragment};

pub(in super::super) struct DeferredPaint {
    pub(in super::super) node_id: u64,
    pub(in super::super) z_index: i32,
    pub(in super::super) order: u64,
    pub(in super::super) fragment: PaintFragment,
    pub(in super::super) clips: Vec<PaintClip>,
}

pub(in super::super) struct DeferredAxisClip {
    pub(in super::super) id: u64,
    pub(in super::super) owner_node_id: u64,
    pub(in super::super) source_owner: (f32, f32, f32, f32),
    pub(in super::super) clip: super::super::types::OverflowClip,
}

pub(in super::super) struct StackingPaintContext {
    pub(in super::super) node_id: u64,
    pub(in super::super) deferred_start: usize,
    pub(in super::super) background_len: usize,
    pub(in super::super) children: Vec<DeferredPaint>,
}
