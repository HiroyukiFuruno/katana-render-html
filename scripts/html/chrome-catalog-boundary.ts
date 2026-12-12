import type { Page } from "playwright";
import type { DynamicViewport, JsonValue } from "./dynamic-state";

export async function inspectChromeCatalogBoundary(
  page: Page,
  caseId: string,
  state: string,
  viewport: DynamicViewport,
): Promise<JsonValue> {
  const args = { state, width: viewport.width };
  switch (caseId) {
    case "typography":
      return page.evaluate(inspectTypographyBoundary, args);
    case "layout":
      return page.evaluate(inspectLayoutBoundary, args);
    case "table":
      return page.evaluate(inspectTableBoundary, args);
    case "decoration":
      return page.evaluate(inspectDecorationBoundary, args);
    case "navigation":
      return page.evaluate(inspectNavigationBoundary, args);
    case "input-state":
      return page.evaluate(inspectInputBoundary, args);
    case "dynamic-dom":
      return page.evaluate(inspectDynamicDomBoundary, args);
    case "events":
      return page.evaluate(inspectEventsBoundary, args);
    case "async":
      return page.evaluate(inspectAsyncBoundary, args);
    case "observers":
      return page.evaluate(inspectObserversBoundary, args);
    case "resources":
      return page.evaluate(inspectResourcesBoundary, args);
    default:
      throw new Error(`No Chrome boundary inspector for ${caseId}`);
  }
}

function inspectDynamicDomBoundary({ state }: { state: string; width: number }): JsonValue {
  if (state !== "expected-state") throw new Error(`Unknown dynamic DOM state: ${state}`);
  const removed = document.querySelector("#old");
  const item = document.querySelector<HTMLParagraphElement>("#root p.ready");
  if (
    removed ||
    !item ||
    item.textContent !== "追加" ||
    item.dataset.state !== "done" ||
    getComputedStyle(item).color !== "rgb(20, 80, 140)" ||
    !item.isConnected
  )
    throw new Error("Dynamic DOM mutation boundary missing");
  return {
    removed: true,
    text: item.textContent,
    state: item.dataset.state,
    color: getComputedStyle(item).color,
  };
}

function inspectEventsBoundary({ state }: { state: string; width: number }): JsonValue {
  if (state !== "expected-state") throw new Error(`Unknown events state: ${state}`);
  const field = document.querySelector<HTMLInputElement>("#field");
  const result = document.querySelector("#result")?.textContent;
  const key = document.querySelector("#keyboard")?.textContent;
  const expected = "capture>bubble>input>capture>bubble>submit";
  if (field?.value !== "入力" || result !== expected || key !== "Shift")
    throw new Error("Real event delivery boundary missing");
  return { inputValue: field.value, eventOrder: result, key };
}

function inspectAsyncBoundary({ state }: { state: string; width: number }): JsonValue {
  if (state !== "expected-state") throw new Error(`Unknown async state: ${state}`);
  const output = document.querySelector("#state")?.textContent ?? "";
  const microtask = output.indexOf("microtask");
  const ready = output.indexOf("ready");
  const timer = output.indexOf("timer");
  if (microtask < 0 || ready <= microtask || timer <= ready)
    throw new Error("Microtask, DOMContentLoaded, and timer order boundary missing");
  return { microtaskBeforeReady: true, readyBeforeTimer: true, output };
}

function inspectObserversBoundary({ state }: { state: string; width: number }): JsonValue {
  if (state !== "expected-state") throw new Error(`Unknown observers state: ${state}`);
  const output = document.querySelector("#state")?.textContent ?? "";
  let callbacks: unknown;
  try {
    callbacks = JSON.parse(output);
  } catch {
    throw new Error("Observer callback log is not valid JSON");
  }
  const observed = document.querySelector("#observed");
  const bounds = observed?.getBoundingClientRect();
  if (
    !Array.isArray(callbacks) ||
    callbacks.join(",") !== "takeRecords,mutation,resize,intersection" ||
    !observed ||
    !bounds ||
    bounds.width <= 0 ||
    bounds.height <= 0
  )
    throw new Error("Mutation, resize, and intersection observer boundary missing");
  return { callbacks, observedWidth: bounds.width, observedHeight: bounds.height };
}

function inspectResourcesBoundary({ state }: { state: string; width: number }): JsonValue {
  if (state !== "expected-state") throw new Error(`Unknown resources state: ${state}`);
  const image = document.querySelector<HTMLImageElement>("#pixel");
  const output = document.querySelector("#state")?.textContent;
  const fonts = document.documentElement.dataset.fonts;
  if (
    image?.complete !== true ||
    image.naturalWidth !== 1 ||
    image.naturalHeight !== 1 ||
    !image.currentSrc.startsWith("data:image/gif;base64,") ||
    output !== "loaded" ||
    fonts !== "ready" ||
    document.fonts.status !== "loaded"
  )
    throw new Error("Image resource and font-ready boundary missing");
  return { imageLoaded: true, naturalWidth: image.naturalWidth, fonts };
}

function inspectTypographyBoundary({ state }: { state: string; width: number }): JsonValue {
  const fractional = (): JsonValue => {
    const element = document.querySelector(".mixed");
    if (!element) throw new Error("Typography boundary target missing");
    const style = getComputedStyle(element);
    if (style.fontSize !== "13.1px" || !style.lineHeight.includes("px"))
      throw new Error("fractional typography boundary missing");
    return { fontSize: style.fontSize, lineHeight: style.lineHeight };
  };
  const nowrap = (): JsonValue => {
    const element = document.querySelector(".nowrap");
    if (!element) throw new Error("Typography boundary target missing");
    if (
      getComputedStyle(element).whiteSpace !== "nowrap" ||
      element.scrollWidth <= element.clientWidth
    )
      throw new Error("nowrap clipping boundary missing");
    return { whiteSpace: "nowrap", overflow: element.scrollWidth - element.clientWidth };
  };
  const longLine = (): JsonValue => {
    const element = document.querySelector("#long-line");
    if (!element) throw new Error("Typography boundary target missing");
    const range = document.createRange();
    range.selectNodeContents(element);
    const lineCount = range.getClientRects().length;
    if (lineCount < 2) throw new Error("authored long-line does not wrap");
    return { lineCount };
  };
  const mixed = (): JsonValue => {
    const element = document.querySelector(".mixed");
    if (!element) throw new Error("Typography boundary target missing");
    const text = element.textContent ?? "";
    if (
      !/[\u3040-\u30ff\u4e00-\u9fff]/.test(text) ||
      !/[A-Za-z]/.test(text) ||
      !element.querySelector("strong")
    )
      throw new Error("mixed typography boundary missing");
    return { mixedScripts: true, strong: true, fontReady: document.fonts.status === "loaded" };
  };
  switch (state) {
    case "fractional-metrics":
      return fractional();
    case "nowrap":
      return nowrap();
    case "long-line":
      return longLine();
    case "ja-en-mixed":
      return mixed();
    default:
      throw new Error(`Unknown typography state: ${state}`);
  }
}

function inspectLayoutBoundary({ state, width }: { state: string; width: number }): JsonValue {
  if (state === "narrow-viewport") {
    const cards = [...document.querySelectorAll(".flex>.card")];
    const first = cards.at(0);
    const second = cards.at(1);
    if (!first || !second || cards.length !== 2)
      throw new Error("responsive flex boundary targets missing");
    const firstTop = first.getBoundingClientRect().top;
    const secondTop = second.getBoundingClientRect().top;
    const wrapped = secondTop > firstTop;
    if (wrapped !== width <= 700) throw new Error(`responsive flex wrapping differs at ${width}px`);
    return {
      width,
      wrapped,
      rows: new Set(cards.map((card) => Math.round(card.getBoundingClientRect().top))).size,
    };
  }
  if (state === "multi-column") {
    const cards = [...document.querySelectorAll(".grid>.card")];
    const grid = document.querySelector(".grid");
    const first = cards.at(0);
    const second = cards.at(1);
    if (
      !grid ||
      !first ||
      !second ||
      getComputedStyle(grid).display !== "grid" ||
      cards.length !== 2 ||
      second.getBoundingClientRect().left <= first.getBoundingClientRect().left
    )
      throw new Error("grid columns boundary missing");
    return { columns: 2 };
  }
  const element = document.querySelector("#min-content");
  if (!element) throw new Error("min-content target missing");
  const range = document.createRange();
  range.selectNodeContents(element);
  const lineCount = range.getClientRects().length;
  if (lineCount < 2 || !element.textContent?.includes("unbreakabletoken"))
    throw new Error("min-content wrapping boundary missing");
  return { wraps: true, lineCount, unbreakableToken: true };
}

function inspectTableBoundary({ state }: { state: string; width: number }): JsonValue {
  const table = document.querySelector("table");
  const badge = document.querySelector(".badge");
  if (!table || !badge) throw new Error("Table boundary target missing");
  if (state === "collapsed-border" && getComputedStyle(table).borderCollapse !== "collapse")
    throw new Error("collapsed border boundary missing");
  if (state === "long-status" && (badge.textContent?.length ?? 0) < 10)
    throw new Error("long status text missing");
  if (
    state === "rich-cell" &&
    (!document.querySelector("tbody strong") ||
      !document.querySelector("tbody small") ||
      document.querySelector("td[rowspan='2']")?.getAttribute("rowspan") !== "2")
  )
    throw new Error("rich table boundary missing");
  return {
    borderCollapse: getComputedStyle(table).borderCollapse,
    longStatus: (badge.textContent?.length ?? 0) >= 10,
    richCell: Boolean(document.querySelector("tbody strong, tbody small")),
  };
}

function inspectDecorationBoundary({ state }: { state: string; width: number }): JsonValue {
  const alert = document.querySelector(".alert");
  const overlay = document.querySelector(".overlay");
  if (!alert || !overlay) throw new Error("Decoration boundary target missing");
  const a = alert.getBoundingClientRect();
  const o = overlay.getBoundingClientRect();
  const overlaps = a.left < o.right && a.right > o.left && a.top < o.bottom && a.bottom > o.top;
  const alertStyle = getComputedStyle(alert);
  const overlayStyle = getComputedStyle(overlay);
  if (!overlaps) throw new Error("decoration paint regions do not overlap");
  if (state === "stacked" && Number(alertStyle.zIndex) <= Number(overlayStyle.zIndex))
    throw new Error("alert stacking order missing");
  if (state === "clipped" && !overlayStyle.clipPath.startsWith("inset("))
    throw new Error("clip-path boundary missing");
  if (state === "translucent" && overlayStyle.opacity !== "0.8")
    throw new Error("translucent opacity boundary missing");
  return {
    overlaps,
    alertZ: Number(alertStyle.zIndex),
    overlayOpacity: Number(overlayStyle.opacity),
    clipPath: overlayStyle.clipPath,
  };
}

function inspectNavigationBoundary({ state }: { state: string; width: number }): JsonValue {
  const links = document.querySelectorAll(".toc-item[href^='#']").length;
  if (state === "all-toc-links" && links !== 3) throw new Error("TOC inventory is incomplete");
  if (state !== "all-toc-links") {
    const destination = state === "top" ? "a" : state === "middle" ? "b" : "c";
    const target = document.querySelector(`#${destination}`);
    if (
      location.hash !== `#${destination}` ||
      !target ||
      target.getBoundingClientRect().height <= 0
    )
      throw new Error("authored TOC navigation did not settle at its destination");
  }
  return { hash: location.hash, scrollY: window.scrollY, allLinks: links };
}

function inspectInputBoundary({ state }: { state: string; width: number }): JsonValue {
  const summary = JSON.parse(document.querySelector("#state-summary")?.textContent ?? "{}");
  if (state === "filled" && summary.name !== "架空の名称")
    throw new Error("input operation did not fill authored value");
  if (state === "selected" && summary.tab !== "advanced")
    throw new Error("tab operation did not select advanced tab");
  if (state === "expanded" && summary.expanded !== true)
    throw new Error("accordion operation did not expand");
  if (state === "disabled" && summary.disabled !== true)
    throw new Error("disabled control boundary missing");
  if (state === "focus-visible" && document.activeElement?.id !== "name")
    throw new Error("Tab operation did not focus the name input");
  return summary;
}
