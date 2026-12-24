use super::{HtmlBrowserError, HtmlBrowserSession, HtmlBrowserSource, HtmlBrowserViewport};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Mutex, OnceLock};

static COLD_OPEN_COMPLETED: AtomicBool = AtomicBool::new(false);
static COLD_OPEN_LOCK: OnceLock<Mutex<()>> = OnceLock::new();

/// Public HTML runtime entry point for browser-equivalent interactive surfaces.
#[derive(Debug, Clone, Copy)]
pub struct HtmlRuntime;

pub type HtmlRuntimeSession = HtmlBrowserSession;

impl HtmlRuntime {
    pub fn open(
        &self,
        source: HtmlBrowserSource,
        viewport: HtmlBrowserViewport,
    ) -> Result<HtmlRuntimeSession, HtmlBrowserError> {
        if COLD_OPEN_COMPLETED.load(Ordering::Acquire) {
            return HtmlBrowserSession::start_in_process(source, viewport);
        }

        let cold_open_lock = lock_cold_open(COLD_OPEN_LOCK.get_or_init(|| Mutex::new(())).lock())?;
        if COLD_OPEN_COMPLETED.load(Ordering::Acquire) {
            drop(cold_open_lock);
            return HtmlBrowserSession::start_in_process(source, viewport);
        }

        let session =
            open_with_initial_font(|| HtmlBrowserSession::start_in_process(source, viewport));
        if session.is_ok() {
            COLD_OPEN_COMPLETED.store(true, Ordering::Release);
        }
        drop(cold_open_lock);
        session
    }
}

// OSの優先言語は初回レイアウトで必ず参照する。初回の文書解析・JS初期化と重ねる。
#[cfg(target_os = "macos")]
fn open_with_initial_font<T>(open: impl FnOnce() -> T) -> T {
    use crate::markdown::svg_rasterize::SvgRasterizeOps;

    std::thread::scope(|scope| {
        // スレッドを作れない場合もレイアウト自身が同じLazyLockを初期化する。
        let _initialization = std::thread::Builder::new()
            .spawn_scoped(scope, || SvgRasterizeOps::initial_html_font_family(None));
        open()
    })
}

#[cfg(not(target_os = "macos"))]
fn open_with_initial_font<T>(open: impl FnOnce() -> T) -> T {
    open()
}

fn lock_cold_open(
    lock: std::sync::LockResult<std::sync::MutexGuard<'_, ()>>,
) -> Result<std::sync::MutexGuard<'_, ()>, HtmlBrowserError> {
    lock.map_err(|_| HtmlBrowserError::RuntimeFailure {
        error: "HTML runtime cold-start lock is unavailable".to_string(),
    })
}

#[cfg(test)]
#[path = "runtime_tests.rs"]
mod tests;
