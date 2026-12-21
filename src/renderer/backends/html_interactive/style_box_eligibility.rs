use super::{CssPosition, CssStyle};

impl CssStyle {
    pub(in super::super) fn can_share_vertical_columns(&self) -> bool {
        // 親の列にまとめると、子の横幅を解決して描画を切り取るボックスがなくなる。
        self.has_plain_static_box()
            && !self.clips_overflow()
            && self.inset_clip.is_none()
            && self.width.is_none()
            && self.min_width.is_none()
            && self.max_width.is_none()
    }

    pub(in super::super) fn has_plain_static_box(&self) -> bool {
        self.background.is_none()
            && self.box_shadow.is_none()
            && self.border_width == 0.0
            && self.border_top_width.is_none()
            && self.border_right_width.is_none()
            && self.border_bottom_width.is_none()
            && self.border_left_width.is_none()
            && self.padding_top == 0.0
            && self.padding_right == 0.0
            && self.padding_bottom == 0.0
            && self.padding_left == 0.0
            && self.position == CssPosition::Static
    }
}
