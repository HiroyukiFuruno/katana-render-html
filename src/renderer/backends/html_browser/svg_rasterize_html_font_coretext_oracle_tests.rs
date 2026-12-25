use super::span::final_span_uses_face_matching;
use objc2_core_foundation::{CFRange, CFString};
use objc2_core_text::{CTFont, CTFontSymbolicTraits, CTFontUIFontType};

const CJK_REFERENCE_CHARACTER: &str = "日";
const JAPANESE_REFERENCE_FAMILY: &str = "Hiragino Kaku Gothic ProN";

pub(super) fn assert_cjk_face_matches_coretext(
    trees: &[serde_json::Value],
    language: &str,
    weight: u64,
) -> Result<(), String> {
    let expected = coretext_fallback_face(language, weight)?;
    // CoreTextの参照文字と同じrequested.text spanだけを照合し、別glyphのfaceを合格にしない。
    let matches_cjk_span = |span: &serde_json::Value| {
        span["requested"]["text"]
            .as_str()
            .is_some_and(|text| text.contains(CJK_REFERENCE_CHARACTER))
    };
    if final_span_uses_face_matching(
        trees,
        weight,
        |name| name == expected,
        &[],
        matches_cjk_span,
    ) {
        return Ok(());
    }
    Err(format!(
        "CoreText fallback mismatch language={language:?} weight={weight} expected={expected:?} observed_faces={:?}",
        trees
            .iter()
            .filter_map(|tree| tree["faces"].as_array())
            .flatten()
            .filter_map(|face| face["source"]["post_script_name"].as_str())
            .collect::<Vec<_>>()
    ))
}

fn coretext_fallback_face(language: &str, weight: u64) -> Result<String, String> {
    let kind = match weight {
        400 => CTFontUIFontType::System,
        700 => CTFontUIFontType::EmphasizedSystem,
        _ => return Err(format!("unsupported system-ui weight {weight}")),
    };
    let language = CFString::from_str(language);
    let base = if language.to_string().starts_with("ja") {
        let family = CFString::from_str(JAPANESE_REFERENCE_FAMILY);
        let regular = unsafe { CTFont::with_name(&family, 16.0, std::ptr::null()) };
        let actual_family = unsafe { regular.family_name() }.to_string();
        if actual_family != JAPANESE_REFERENCE_FAMILY {
            return Err(format!(
                "CoreText Japanese family mismatch expected={JAPANESE_REFERENCE_FAMILY:?} observed={actual_family:?}"
            ));
        }
        if weight == 700 {
            unsafe {
                regular
                    .copy_with_symbolic_traits(
                        16.0,
                        std::ptr::null(),
                        CTFontSymbolicTraits::BoldTrait,
                        CTFontSymbolicTraits::BoldTrait,
                    )
                    .ok_or_else(|| "CoreText Japanese bold face unavailable".to_owned())?
            }
        } else {
            regular
        }
    } else {
        unsafe { CTFont::new_ui_font_for_language(kind, 16.0, Some(&language)) }
            .ok_or_else(|| format!("CoreText system-ui base unavailable language={language:?}"))?
    };
    let text = CFString::from_str(CJK_REFERENCE_CHARACTER);
    let range = CFRange {
        location: 0,
        length: text.length(),
    };
    let fallback = unsafe { base.for_string_with_language(&text, range, Some(&language)) };
    let name = unsafe { fallback.post_script_name() }.to_string();
    (!name.is_empty())
        .then_some(name)
        .ok_or_else(|| format!("CoreText fallback face unavailable language={language:?}"))
}
