use super::super::layout::HtmlLayoutRenderer;
use super::super::style::CssStyle;
use super::super::types::OverflowClip;

impl HtmlLayoutRenderer {
    pub(in crate::renderer::backends::html_interactive) fn inset_clip(
        &mut self,
        start: usize,
        node_id: u64,
        style: &CssStyle,
    ) -> Option<OverflowClip> {
        let shape = style.inset_clip?;
        let items = &mut self.element_boxes[start..];
        let owner = items.iter().find(|item| item.node_id == node_id)?;
        let [top, right, bottom, left] = shape.offsets;
        let (x, width) = clipped_axis(
            owner.x,
            owner.width,
            left.resolve(owner.width),
            right.resolve(owner.width),
        );
        let (y, height) = clipped_axis(
            owner.y,
            owner.height,
            top.resolve(owner.height),
            bottom.resolve(owner.height),
        );
        let horizontal = shape.horizontal.map(|r| r.resolve(width));
        let vertical = shape.vertical.map(|r| r.resolve(height));
        let factor = corner_scale(width, height, horizontal, vertical);
        let radii = std::array::from_fn(|i| (horizontal[i] * factor, vertical[i] * factor));
        let clip =
            OverflowClip::new(node_id, x, y, width, height, 0.0, 0.0).with_corner_radii(radii);
        // clip-path は自身の背景と固定配置の子孫にも適用し、レイアウト寸法は変えない。
        for item in items {
            item.overflow_clips.push(clip);
        }
        Some(clip)
    }
}

fn clipped_axis(origin: f32, extent: f32, near: f32, far: f32) -> (f32, f32) {
    let sum = near + far;
    if sum > extent && sum > 0.0 {
        (origin + extent * (near / sum), 0.0)
    } else {
        (origin + near, (extent - sum).max(0.0))
    }
}

fn corner_scale(width: f32, height: f32, x: [f32; 4], y: [f32; 4]) -> f32 {
    let mut factor = 1.0_f32;
    for (sum, extent) in [
        (x[0] + x[1], width),
        (x[2] + x[3], width),
        (y[0] + y[3], height),
        (y[1] + y[2], height),
    ] {
        if sum > extent {
            factor = factor.min(extent / sum);
        }
    }
    factor
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn clip_scales_overlapping_offsets_and_radii_proportionally() {
        assert_eq!(clipped_axis(3.0, 60.0, 60.0, 30.0), (43.0, 0.0));
        assert_eq!(clipped_axis(3.0, 60.0, -4.0, 5.0), (-1.0, 59.0));
        assert_eq!(corner_scale(100.0, 40.0, [40.0; 4], [40.0; 4]), 0.5);
    }
}
