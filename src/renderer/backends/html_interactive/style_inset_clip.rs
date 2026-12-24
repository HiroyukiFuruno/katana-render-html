use super::super::value::split_top_level_whitespace;
use super::super::{BOX_EDGE_COUNT, CssLength, CssStyle};

#[derive(Debug, Clone, Copy, PartialEq)]
pub(in crate::renderer::backends::html_interactive) struct InsetClip {
    pub(crate) offsets: [CssLength; BOX_EDGE_COUNT],
    pub(crate) horizontal: [CssLength; BOX_EDGE_COUNT],
    pub(crate) vertical: [CssLength; BOX_EDGE_COUNT],
}

impl CssStyle {
    pub(in crate::renderer::backends::html_interactive::style) fn apply_clip_path(
        &mut self,
        value: &str,
        inherited: &Self,
    ) {
        let value = value.trim().to_ascii_lowercase();
        match value.as_str() {
            "inherit" => self.inset_clip = inherited.inset_clip,
            "initial" | "unset" | "none" => self.inset_clip = None,
            _ => {
                if let Some(clip) = self.parse_inset_clip(&value) {
                    self.inset_clip = Some(clip);
                }
            }
        }
    }

    fn parse_inset_clip(&self, value: &str) -> Option<InsetClip> {
        let arguments = value.strip_prefix("inset(")?.strip_suffix(')')?;
        let tokens = split_top_level_whitespace(arguments);
        let round = tokens.iter().position(|&token| token == "round");
        let offsets =
            self.bridge_box_sides(&tokens[..round.unwrap_or(tokens.len())].join(" "), true)?;
        let radii = round.map_or_else(|| String::from("0"), |at| tokens[at + 1..].join(" "));
        let (horizontal, vertical) = radii.split_once('/').unwrap_or((&radii, &radii));
        Some(InsetClip {
            offsets,
            horizontal: self.bridge_box_sides(horizontal, false)?,
            vertical: self.bridge_box_sides(vertical, false)?,
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn element(value: &str, parent: &CssStyle) -> CssStyle {
        CssStyle::from_element(
            "div",
            &[("style".into(), format!("clip-path: {value}"))],
            parent,
        )
    }

    #[test]
    fn inset_expands_signed_edges_and_elliptical_corners() -> Result<(), String> {
        let style = element(
            "INSET(5% -2px 4px round 3px 4px / 10%)",
            &CssStyle::browser_default(),
        );
        let clip = style.inset_clip.ok_or("missing inset")?;
        assert_eq!(
            clip.offsets.map(|v| v.resolve(200.0)),
            [10.0, -2.0, 4.0, -2.0]
        );
        assert_eq!(
            clip.horizontal.map(|v| v.resolve(200.0)),
            [3.0, 4.0, 3.0, 4.0]
        );
        assert_eq!(clip.vertical.map(|v| v.resolve(50.0)), [5.0; 4]);
        Ok(())
    }

    #[test]
    fn inset_is_non_inherited_and_invalid_declarations_are_atomic() {
        let root = CssStyle::browser_default();
        let parent = element("inset(3px)", &root);
        assert!(parent.inset_clip.is_some());
        assert!(
            CssStyle::from_element("div", &[], &parent)
                .inset_clip
                .is_none()
        );
        assert_eq!(element("inherit", &parent).inset_clip, parent.inset_clip);
        let mut current = parent.clone();
        for invalid in [
            "inset()",
            "inset(1px round)",
            "inset(2px round -1px)",
            "inset(0 0 0 0 0)",
        ] {
            current.apply_clip_path(invalid, &root);
            assert_eq!(current.inset_clip, parent.inset_clip);
        }
        current.apply_clip_path("none", &root);
        assert_eq!(current.inset_clip, None);
    }
}
