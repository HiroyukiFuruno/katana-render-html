use super::{
    HtmlBrowserError, HtmlBrowserFrame, HtmlBrowserSession, HtmlBrowserSessionState,
    HtmlBrowserViewport,
};
const RGBA_BYTES_PER_PIXEL: usize = 4;

impl HtmlBrowserSession {
    pub(super) fn close_on_failure<T>(
        &mut self,
        result: Result<T, HtmlBrowserError>,
    ) -> Result<T, HtmlBrowserError> {
        match result {
            Err(error) => {
                let _ = self.close();
                Err(error)
            }
            Ok(value) => Ok(value),
        }
    }

    pub(super) fn resize_or_close_on_failure(
        &mut self,
        viewport: super::HtmlBrowserViewport,
    ) -> Result<(), HtmlBrowserError> {
        let result = (|| {
            let interactive = self
                .interactive
                .as_mut()
                .ok_or(HtmlBrowserError::RuntimeNotStarted)?;
            if let Some(pixels) = take_resize_backing(self.latest_frame.as_mut(), viewport) {
                interactive.resize_with_rgba(viewport, pixels)?;
            } else {
                interactive.resize(viewport)?;
            }
            self.viewport = viewport;
            self.sync_interactive_state()
        })();
        self.close_on_failure(result)
    }

    pub fn close(&mut self) -> Result<(), HtmlBrowserError> {
        if self.state == HtmlBrowserSessionState::Closed {
            return Ok(());
        }
        self.state = HtmlBrowserSessionState::Closed;
        self.interactive = None;
        let raw_html = std::mem::take(&mut self.source.raw_html);
        drop(raw_html);
        self.latest_frame = None;
        self.latest_scroll_metrics = None;
        self.frame_update_pending = false;
        self.pending_navigation = None;
        Ok(())
    }
}

fn take_resize_backing(
    previous: Option<&mut HtmlBrowserFrame>,
    viewport: HtmlBrowserViewport,
) -> Option<Vec<u8>> {
    let previous = previous?;
    let needed = (viewport.width as usize)
        .checked_mul(viewport.height as usize)?
        .checked_mul(RGBA_BYTES_PER_PIXEL)?;
    if previous.viewport == viewport || previous.pixels.capacity() < needed {
        return None;
    }
    /* WHY: 世代とoriginを検証に残し、失敗時に閉じる同期resizeの間だけ確保領域を移す。 */
    Some(std::mem::take(&mut previous.pixels))
}

impl Drop for HtmlBrowserSession {
    fn drop(&mut self) {
        let _ = self.close();
    }
}
