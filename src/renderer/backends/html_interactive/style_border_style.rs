use super::CssStyle;

#[derive(Debug, Clone, Copy, Default, PartialEq, Eq)]
pub(in crate::renderer::backends::html_interactive) enum CssBorderStyle {
    #[default]
    None,
    Dashed,
    Dotted,
    Solid,
}

impl CssStyle {
    pub(in crate::renderer::backends::html_interactive) fn used_border_width(
        &self,
        side_style: Option<CssBorderStyle>,
        side_width: Option<f32>,
    ) -> f32 {
        if side_style.unwrap_or(self.border_style) == CssBorderStyle::None {
            0.0
        } else {
            side_width.unwrap_or(self.border_width)
        }
    }

    pub(in crate::renderer::backends::html_interactive) fn border_is_none(&self) -> bool {
        self.border_style == CssBorderStyle::None
    }

    pub(in crate::renderer::backends::html_interactive) fn border_has_dash_style(&self) -> bool {
        [
            self.border_top_style,
            self.border_right_style,
            self.border_bottom_style,
            self.border_left_style,
        ]
        .into_iter()
        .any(|edge| {
            matches!(
                edge.unwrap_or(self.border_style),
                CssBorderStyle::Dashed | CssBorderStyle::Dotted
            )
        })
    }
}
