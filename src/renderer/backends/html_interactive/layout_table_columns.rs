#[cfg(test)]
use super::super::super::super::html_document::HtmlDocumentNode;
use super::super::super::document::{TableCell, TableGrid};
use super::super::super::style::{CssLength, CssStyle};
use super::{collapsed_border_width, table_cell_style};

#[path = "layout_table_columns_distribution.rs"]
mod distribution;
use distribution::{
    all_widths_declared, declared_width_values, declared_widths_need_remainder,
    distribute_percentage_guess, enforce_minimum_widths, fill_undersubscribed_declared_widths,
    preferred_widths, resolve_flexible_widths, specified_width,
};

#[path = "layout_table_intrinsic.rs"]
mod intrinsic;
use intrinsic::TableIntrinsic;

#[path = "layout_table_grid_widths.rs"]
mod grid_widths;
#[path = "layout_table_percentage.rs"]
mod percentage;

pub(crate) struct TableColumnWidths;

impl TableColumnWidths {
    pub(crate) fn resolve(
        rows: &[Vec<TableCell>],
        column_count: usize,
        available: f32,
        inherited: &CssStyle,
    ) -> Vec<f32> {
        let (widths, percentages_only) =
            declared_table_column_widths(rows, column_count, available, inherited);
        let minimums = intrinsic_table_column_widths(rows, column_count, inherited);
        if minimums.iter().sum::<f32>() >= available && all_widths_declared(&widths) {
            return declared_width_values(widths);
        }
        if minimums.iter().sum::<f32>() >= available {
            return minimums;
        }
        let preferred = preferred_widths(&widths, &minimums);
        if preferred.iter().sum::<f32>() > available {
            if all_widths_declared(&widths) {
                if percentages_only
                    && let Some(columns) = percentage::constrained(&widths, &minimums, available)
                {
                    return columns;
                }
                return distribute_percentage_guess(&widths, &minimums, available);
            }
            return enforce_minimum_widths(preferred, minimums, available);
        }
        if percentages_only
            && let Some(columns) = percentage::with_room(&widths, &minimums, available)
        {
            return columns;
        }
        if declared_widths_need_remainder(&widths, &preferred, available) {
            return fill_undersubscribed_declared_widths(&widths, &minimums, available);
        }
        let specified = specified_width(&widths, &minimums, available);
        resolve_flexible_widths(widths, minimums, available, specified)
    }

    pub(crate) fn resolve_grid(
        rows: &[Vec<TableCell>],
        grid: &TableGrid,
        available: f32,
        inherited: &CssStyle,
    ) -> Vec<f32> {
        grid_widths::resolve(rows, grid, available, inherited)
    }
}

fn intrinsic_table_column_widths(
    rows: &[Vec<TableCell>],
    column_count: usize,
    inherited: &CssStyle,
) -> Vec<f32> {
    let mut widths = vec![0.0_f32; column_count];
    for row in rows {
        for (column_index, cell) in row.iter().enumerate().take(column_count) {
            let style = table_cell_style(cell, 0, inherited);
            let node = super::super::super::super::html_document::HtmlDocumentNode::Element {
                node_id: 0,
                tag: cell.tag.clone(),
                attributes: cell.attributes.clone(),
                children: cell.children.clone(),
            };
            let intrinsic = TableIntrinsic::min_content_width(&node, &style);
            let border_adjustment = if style.border_collapse {
                collapsed_border_width(style.border_left_width(), &style)
                    + collapsed_border_width(style.border_right_width(), &style)
            } else {
                0.0
            };
            widths[column_index] =
                widths[column_index].max((intrinsic - border_adjustment).max(0.0));
        }
    }
    widths
}

fn declared_table_column_widths(
    rows: &[Vec<TableCell>],
    column_count: usize,
    available: f32,
    inherited: &CssStyle,
) -> (Vec<Option<f32>>, bool) {
    let mut percentages_only = true;
    let mut widths = vec![None; column_count];
    for (column_index, slot) in widths.iter_mut().enumerate() {
        let Some(cell) = rows.iter().find_map(|row| row.get(column_index)) else {
            continue;
        };
        let cell_style = table_cell_style(cell, 0, inherited);
        let declared_width = cell_style
            .width
            .as_ref()
            .map(|width| width.resolve(available));
        if let Some(width) = declared_width
            && width.is_finite()
            && width > 0.0
        {
            percentages_only &= matches!(cell_style.width, Some(CssLength::Percent(_)));
            *slot = Some(width);
        }
    }
    (widths, percentages_only)
}

#[cfg(test)]
#[path = "column_width_tests/layout_table_declared_widths.rs"]
mod column_width_tests;
#[cfg(test)]
#[path = "column_width_tests/layout_table_distribution.rs"]
mod distribution_tests;

#[cfg(test)]
mod tests {
    use super::{CssStyle, HtmlDocumentNode, TableIntrinsic};

    fn width(text: &str, white_space: &str) -> f32 {
        let style = CssStyle::from_attributes(
            &[(
                "style".to_string(),
                format!("font-family:Arial;font-size:12px;white-space:{white_space}"),
            )],
            &CssStyle::browser_default(),
        );
        TableIntrinsic::min_content_width(&HtmlDocumentNode::Text(text.to_string()), &style)
    }

    #[test]
    fn table_min_content_uses_css_breaks_for_mixed_text_cases() {
        let japanese = width("日本語本文", "normal");
        let punctuation = width("日本語、本文。", "normal");
        let latin = width("alpha beta", "normal");
        let mixed = width("ABC日本語DEF", "normal");
        let nowrap = width("日本語本文", "nowrap");
        let emoji = width("👩‍💻資料", "normal");
        assert!(japanese > 0.0 && japanese < nowrap);
        assert!(punctuation >= japanese);
        assert!(latin > 0.0 && latin < nowrap);
        assert!(mixed > 0.0 && mixed < nowrap);
        assert!(emoji > 0.0 && emoji <= nowrap);
    }
}
