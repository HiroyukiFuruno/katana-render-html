import { type CatalogCase, loadFeatureCatalog } from "./feature-catalog";
import type { StageViewport } from "./stage-score";
import { tupleKey } from "./stage-score-suite-values";

export function requiredTuples(catalog: {
  scriptCases: CatalogCase[];
  visualAspects: CatalogCase[];
}): Set<string> {
  const result = new Set<string>();
  const viewports = [
    { width: 1280, height: 900, scale: 1 },
    { width: 960, height: 720, scale: 1 },
    { width: 620, height: 900, scale: 1 },
  ];
  for (const entry of [...catalog.visualAspects, ...catalog.scriptCases]) {
    const states =
      entry.mode === "script" ? [entry.expectedStateId ?? ""] : (entry.boundaryStates ?? []);
    for (const state of states)
      for (const viewport of viewports) result.add(tupleKey(entry.id, state, viewport));
  }
  return result;
}

/** Returns the catalog-authoritative condition inventory used by validation and capture. */
export function requiredStageScoreTuples(
  catalog: { scriptCases: CatalogCase[]; visualAspects: CatalogCase[] } = loadFeatureCatalog(),
): Array<{
  conditionId: string;
  caseId: string;
  state: string;
  operationKind: string;
  targetSelector?: string;
  viewport: StageViewport;
}> {
  return [...requiredTuples(catalog)]
    .map((tuple) => {
      const match = /^(.*)\/([^/]+)\/(\d+)x(\d+)@(\d+(?:\.\d+)?)$/.exec(tuple);
      if (!match) throw new Error(`invalid required stage tuple: ${tuple}`);
      const [, caseId, state, width, height, scale] = match;
      if (!caseId || !state || !width || !height || !scale)
        throw new Error(`invalid required stage tuple: ${tuple}`);
      return {
        conditionId: tuple,
        caseId,
        state,
        ...catalogOperationIdentity(caseId, state),
        viewport: { width: Number(width), height: Number(height), scale: Number(scale) },
      };
    })
    .sort((left, right) => left.conditionId.localeCompare(right.conditionId));
}

export function catalogOperationIdentity(
  caseId: string,
  state: string,
): { operationKind: string; targetSelector?: string } {
  const scriptKinds: Record<string, string> = {
    "dynamic-dom": "script-load-observe",
    events: "script-real-events",
    async: "script-await-timer-microtask",
    observers: "script-await-mutation-delivery",
    resources: "script-await-resource-font",
  };
  const scriptKind = scriptKinds[caseId];
  if (scriptKind) return { operationKind: scriptKind };
  const targets: Record<string, string> = {
    "typography/ja-en-mixed": ".mixed",
    "typography/fractional-metrics": ".mixed",
    "typography/nowrap": ".nowrap",
    "typography/long-line": "#long-line",
    "layout/narrow-viewport": ".flex",
    "layout/multi-column": ".grid",
    "layout/min-content": "#min-content",
    "table/long-status": ".badge",
    "table/collapsed-border": "table",
    "table/rich-cell": "tbody",
    "navigation/top": "#toc-a",
    "navigation/middle": "#toc-b",
    "navigation/bottom": "#toc-c",
    "navigation/all-toc-links": ".sidebar .toc-item[href^='#']",
    "input-state/empty": "#name",
    "input-state/filled": "#name",
    "input-state/selected": "#tab-advanced",
    "input-state/expanded": "#accordion",
    "input-state/disabled": "#disabled",
    "input-state/focus-visible": "#name",
    "decoration/stacked": ".alert",
    "decoration/clipped": ".overlay",
    "decoration/translucent": ".overlay",
  };
  const targetSelector = targets[`${caseId}/${state}`];
  if (!targetSelector) throw new Error(`missing finite condition target: ${caseId}/${state}`);
  const inputKind: Record<string, string> = {
    empty: "input-state-empty",
    filled: "input-state-filled-save",
    selected: "input-state-selected",
    expanded: "input-state-expanded",
    disabled: "input-state-disabled-observe",
    "focus-visible": "input-state-focus-visible-tab",
  };
  if (caseId === "input-state") {
    const operationKind = inputKind[state];
    if (!operationKind) throw new Error(`missing input operation: ${state}`);
    return { operationKind, targetSelector };
  }
  if (caseId === "navigation")
    return {
      operationKind:
        state === "all-toc-links" ? "navigation-all-pointer-clicks" : "navigation-pointer-click",
      targetSelector,
    };
  return { operationKind: "load-and-observe-target", targetSelector };
}
