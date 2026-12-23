use super::super::raster_identity::RasterIdentity;
use super::{HtmlBrowserError, HtmlBrowserFrame, HtmlInteractiveSession, runtime_failure};

impl HtmlInteractiveSession {
    pub(in crate::renderer::backends) fn refresh_preserving_frame(
        &mut self,
        frame: &mut HtmlBrowserFrame,
    ) -> Result<bool, HtmlBrowserError> {
        if frame.viewport != self.viewport
            || frame.origin != self.source.origin
            || frame.generation != self.generation
            || self.latest_frame.is_some()
        {
            self.refresh_frame()?;
            return Ok(false);
        }
        self.viewport.validate()?;
        #[cfg(all(test, target_os = "macos"))]
        let _font_observer =
            crate::markdown::svg_rasterize::SvgRasterizeOps::font_work_frame_scope();
        let generation = self.generation + 1;
        let total_started = self.trace.start();
        let (render, metrics, pixels, retained, identity) = self.font_cache.clone().with_frame(|| {
            let render = self.layout_frame(generation, false)?;
            let metrics = self.frame_metrics(generation, &render)?;
            let identity = RasterIdentity::capture(&render, frame.pixels.len());
            // 公開中のフレームには読み取り専用の参照だけを渡している。
            // 同じ世代の画素を使う場合も、ヒット領域とスクロール情報は更新する。
            if identity.is_some() && identity == self.last_raster {
                let pixels = std::mem::take(&mut frame.pixels);
                return Ok((render, metrics, pixels, false, identity));
            }
            let started = self.trace.start();
            let (raster, retained) =
                crate::markdown::svg_rasterize::SvgRasterizeOps::rasterize_html_svg_preserving_backing(
                    &render.svg, 1.0, &render.generated_clip_provenance,
                    render.generated_html_text_provenance.provenance(),
                    (self.viewport.width, self.viewport.height),
                    std::mem::take(&mut frame.pixels),
                );
            let retained = if let Some(retained) = retained {
                frame.pixels = retained;
                true
            } else {
                false
            };
            let raster = raster.map_err(|error| runtime_failure(error.to_string()))?;
            if retained {
                self.validate_raster_dimensions(raster.width, raster.height)?;
            }
            self.trace.finish(generation, "svg_rasterize", started, &[("rgba_bytes", raster.rgba.len())]);
            Ok::<_, HtmlBrowserError>((render, metrics, raster.rgba, retained, identity))
        })?;
        let started = self.trace.start();
        if retained {
            self.store_frame(render, pixels)?;
        } else {
            frame.pixels = pixels;
            self.last_raster = identity;
            frame.generation = generation;
            frame.scroll_y = metrics.scroll_y;
            frame.content_height = metrics.content_height;
            self.generation = generation;
            self.latest_scroll_metrics = Some(metrics);
            #[cfg(all(test, target_os = "macos"))]
            super::super::session_render_layout::font_work::frame(Some(frame), &self.source);
            self.store_layout_geometry(render);
        }
        self.trace.finish(generation, "frame_store", started, &[]);
        self.trace
            .finish(generation, "frame_total", total_started, &[]);
        Ok(!retained)
    }
}
