use super::{CssFloat, CssOverflowAxis, CssPosition, CssStyle};
use taffy::style::Display;

impl CssStyle {
    pub(in super::super) fn is_out_of_flow(&self) -> bool {
        matches!(self.position, CssPosition::Absolute | CssPosition::Fixed)
    }

    pub(in super::super) fn establishes_block_formatting_context(&self) -> bool {
        let (overflow_x, overflow_y) = self.computed_overflow_axes();
        self.inline_block
            || self.float != CssFloat::None
            || self.is_out_of_flow()
            || self.display == Display::FlowRoot
            || overflow_axis_establishes_block_formatting_context(overflow_x)
            || overflow_axis_establishes_block_formatting_context(overflow_y)
    }
}

fn overflow_axis_establishes_block_formatting_context(axis: CssOverflowAxis) -> bool {
    matches!(
        axis,
        CssOverflowAxis::Hidden | CssOverflowAxis::Auto | CssOverflowAxis::Scroll
    )
}
