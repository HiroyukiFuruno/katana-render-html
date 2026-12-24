import type { Page } from "playwright";

// スクロール座標の到達後に IntersectionObserver がスタイルを更新する。
// 目次の色などが遷移中のフレームを参照画像にしない。
export async function waitForScrollPaint(page: Page): Promise<void> {
  await page.evaluate(async () => {
    await new Promise<void>((resolve) => requestAnimationFrame(() => resolve()));
    await new Promise<void>((resolve) => requestAnimationFrame(() => resolve()));
  });
  // Playwright は predicate の戻り値の真偽で再試行するため、Promise は返さない。
  await page.waitForFunction(() => {
    return !document.getAnimations().some(
      (animation) =>
        animation instanceof CSSTransition &&
        (animation.pending || animation.playState === "running"),
    );
  });
}

export async function waitForScrollSettled(page: Page, requested: number): Promise<number> {
  await page.evaluate(
    (value) => window.scrollTo({ top: value, left: 0, behavior: "auto" }),
    requested,
  );
  await page.waitForFunction((value) => {
    const element = document.scrollingElement;
    const max = Math.max(0, (element?.scrollHeight ?? 0) - window.innerHeight);
    const target = Math.min(Math.max(value, 0), max);
    const current = window.scrollY;
    return Math.abs(current - target) <= 0.01;
  }, requested);
  await waitForScrollPaint(page);
  return await page.evaluate(() => window.scrollY);
}

export async function waitForAnchorSettled(page: Page, expectedHash: string): Promise<void> {
  await page.waitForFunction((hash) => {
    if (window.location.hash !== hash) return false;
    const target = document.getElementById(decodeURIComponent(hash.slice(1)));
    if (!target) return false;
    const scrolling = document.scrollingElement;
    const margin = Number.parseFloat(getComputedStyle(target).scrollMarginTop) || 0;
    const padding = scrolling
      ? Number.parseFloat(getComputedStyle(scrolling).scrollPaddingTop) || 0
      : 0;
    const maximum = Math.max(0, (scrolling?.scrollHeight ?? 0) - window.innerHeight);
    const destination = Math.round(
      Math.min(
        maximum,
        Math.max(0, target.getBoundingClientRect().top + window.scrollY - margin - padding),
      ),
    );
    return Math.abs(window.scrollY - destination) <= 1;
  }, expectedHash);
  await page.evaluate(async () => {
    const id = decodeURIComponent(window.location.hash.replace(/^#/, ""));
    const target = id ? document.getElementById(id) : null;
    const visible = (): boolean => {
      if (target === null) return true;
      const rect = target.getBoundingClientRect();
      return rect.bottom >= 0 && rect.top <= window.innerHeight;
    };
    let previous = window.scrollY;
    for (;;) {
      await new Promise<void>((resolve) => requestAnimationFrame(() => resolve()));
      const current = window.scrollY;
      if (visible() && Math.abs(current - previous) <= 0.01) {
        await new Promise<void>((resolve) => requestAnimationFrame(() => resolve()));
        if (visible() && Math.abs(window.scrollY - current) <= 0.01) return;
      }
      previous = current;
    }
  });
  await waitForScrollPaint(page);
}
