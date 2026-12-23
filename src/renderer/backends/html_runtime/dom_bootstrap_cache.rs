#[cfg(all(target_os = "macos", target_arch = "aarch64"))]
mod cached {
    use super::super::script::{DOM_BOOTSTRAP, HtmlTryCatchScope};
    use super::super::types::HtmlRuntimeError;
    use super::super::{evaluation, exception::exception_message, execution::ExecutionBudget};
    use crate::private_v8 as v8;
    use katana_js_runtime::JsRuntime;
    use sha2::{Digest, Sha256};
    use std::sync::OnceLock;

    const CACHE: &[u8] = include_bytes!("dom_bootstrap.cache");
    const SOURCE_SHA: [u8; 32] = [
        32, 39, 21, 65, 117, 245, 158, 118, 25, 73, 91, 20, 81, 135, 106, 188, 231, 116, 215, 88,
        212, 229, 122, 239, 12, 110, 44, 29, 147, 194, 248, 43,
    ];
    static SOURCE_MATCHES: OnceLock<bool> = OnceLock::new();
    static SOURCE_UTF16: OnceLock<Box<[u16]>> = OnceLock::new();

    type CompiledScript<'s> = (v8::Local<'s, v8::Script>, bool);

    struct CompatibleCache(&'static [u8]);

    impl CompatibleCache {
        fn bundled() -> Option<Self> {
            let (header, payload) = CACHE.split_at_checked(4)?;
            let version = u32::from_le_bytes(header.try_into().ok()?);
            if version != JsRuntime::cached_data_version_tag()
                || !*SOURCE_MATCHES.get_or_init(|| {
                    Sha256::digest(DOM_BOOTSTRAP.as_bytes()).as_slice() == SOURCE_SHA
                })
            {
                return None;
            }
            Some(Self(payload))
        }

        fn compile<'s>(
            &self,
            scope: &mut v8::PinScope<'s, '_>,
        ) -> Result<Option<CompiledScript<'s>>, HtmlRuntimeError> {
            // 固定のスクリプトを開くたびにUTF-8から変換する必要はない。
            let source_utf16 = SOURCE_UTF16.get_or_init(|| DOM_BOOTSTRAP.encode_utf16().collect());
            let source = v8::String::new_from_two_byte(scope, source_utf16, Default::default())
                .ok_or_else(evaluation::source_allocation_error)?;
            let name = v8::String::new(scope, super::NAME)
                .ok_or_else(evaluation::filename_allocation_error)?;
            // SAFETY: このキャッシュは同梱DOMソースと同じoriginで生成した配布物。
            // ソースのSHAと初期化済みV8の互換タグが一致する場合に限り読み込む。
            Ok(unsafe { JsRuntime::compile_with_trusted_cache(scope, source, name, self.0) })
        }
    }

    pub(super) fn evaluate_cached(
        scope: &mut HtmlTryCatchScope<'_, '_, '_, '_>,
    ) -> Option<Result<(), HtmlRuntimeError>> {
        let cache = CompatibleCache::bundled()?;
        let budget = ExecutionBudget::start(scope);
        let result = (|| {
            let (script, _) = cache
                .compile(scope)?
                .ok_or_else(|| HtmlRuntimeError::JavaScriptCompile(exception_message(scope)))?;
            evaluation::run_unbounded(scope, script).map(|_| ())
        })();
        Some(budget.finish().and(result))
    }

    #[cfg(test)]
    #[test]
    fn bundled_dom_cache_is_accepted_by_the_runtime() {
        JsRuntime::initialize();
        JsRuntime::with_context(|scope| {
            let Some(cache) = CompatibleCache::bundled() else {
                panic!("bundled DOM script or V8 tag does not match");
            };
            assert!(matches!(cache.compile(scope), Ok(Some((_, true)))));
        });
    }
}

const NAME: &str = "krr-html-dom-bootstrap";

pub(super) fn evaluate(
    scope: &mut super::script::HtmlTryCatchScope<'_, '_, '_, '_>,
) -> Result<(), super::types::HtmlRuntimeError> {
    #[cfg(all(target_os = "macos", target_arch = "aarch64"))]
    if let Some(result) = cached::evaluate_cached(scope) {
        return result;
    }
    super::evaluation::evaluate(scope, NAME, super::script::DOM_BOOTSTRAP)
}
