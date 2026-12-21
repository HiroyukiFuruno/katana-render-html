import fs from "node:fs";
import path from "node:path";
import type { JsonValue } from "./dynamic-state";
import { readExpectedState } from "./feature-catalog";
import { sha256File } from "./reference-capture";
import type {
  JsonObject,
  NavigationFixture,
  PointerTraceOptions,
} from "./stage-score-suite_test_types";

export function navigationLinkFixtures(
  temporary: string,
  png: string,
  sourceSha: string,
  index: number,
  viewportHeight: number,
): NavigationFixture {
  const destinations = ["#a", "#b", "#c"];
  const firstTargetNodeId = 10 + index * destinations.length;
  const finalScrollY = 30 + destinations.length - 1;
  const contentHeight = viewportHeight + finalScrollY;
  const links = destinations.map((destination, linkIndex) => {
    const capturePath = path.join(temporary, `navigation-${index}-${linkIndex}.png`);
    fs.copyFileSync(png, capturePath);
    const scrollY = 30 + linkIndex;
    const previousScrollY = linkIndex === 0 ? 0 : 29 + linkIndex;
    const startGeneration = 1 + linkIndex * 3;
    const targetNodeId = firstTargetNodeId + linkIndex;
    const hashBefore = linkIndex === 0 ? "" : (destinations[linkIndex - 1] ?? "");
    return {
      destination,
      hash: destination,
      scrollY,
      capturePath,
      captureSha256: sha256File(capturePath),
      targetVisible: true,
      hashBefore,
      hashAfter: destination,
      frame: { generation: startGeneration + 3, contentHeight, scrollY },
      pointerTrace: pointerTrace(targetNodeId, 20 + linkIndex * 10, {
        startGeneration,
        startScrollY: previousScrollY,
        finalScrollY: scrollY,
      }),
      sourceSha256: sourceSha,
    };
  });
  return { links, targetNodeId: firstTargetNodeId };
}

export function pointerTrace(
  targetNodeId: number,
  coordinate: number,
  options: PointerTraceOptions,
): JsonValue[] {
  return ["move", "down", "up"].map((kind, index) => ({
    kind,
    targetNodeId,
    x: coordinate,
    y: coordinate,
    preFrame: {
      generation: options.startGeneration + index,
      scrollY: options.startScrollY,
    },
    postFrame: {
      generation: options.startGeneration + index + 1,
      scrollY: index === 2 ? options.finalScrollY : options.startScrollY,
    },
  }));
}

export function scriptRealEventsFixture(
  sourceSha: string,
  selector: string | undefined,
): JsonObject {
  const initial = { result: "", key: "" };
  const shifted = { result: "", key: "Shift" };
  const expected = readExpectedState(
    path.resolve("tests/fixtures/html/aspects/script-events.html"),
  );
  return {
    schema: "krr-html84-operation-evidence-v1",
    kind: "script-real-events",
    status: "observed",
    sourceSha256Before: sourceSha,
    sourceSha256After: sourceSha,
    preFrame: { generation: 1, scrollY: 0 },
    postFrame: { generation: 10, scrollY: 0 },
    target: { selector: selector ?? "#field", nodeId: 2, visible: true },
    state: { before: initial, after: expected },
    steps: scriptRealEventSteps(initial, shifted),
    delivery: "session-load",
    events: scriptRealEventRecords(initial, shifted, expected),
  };
}

function scriptRealEventSteps(initial: JsonValue, shifted: JsonValue): JsonValue[] {
  return [
    ...pointerTrace(2, 20, { startGeneration: 1, startScrollY: 0, finalScrollY: 0 }),
    { kind: "text", targetNodeId: 2, text: "入力", stateBefore: initial, stateAfter: initial },
    { kind: "key_down", targetNodeId: 2, key: "Shift", stateBefore: initial, stateAfter: shifted },
    { kind: "key_up", targetNodeId: 2, key: "Shift", stateBefore: shifted, stateAfter: shifted },
    ...pointerTrace(4, 40, { startGeneration: 7, startScrollY: 0, finalScrollY: 0 }),
  ];
}

function scriptRealEventRecords(
  initial: JsonValue,
  shifted: JsonValue,
  expected: JsonValue,
): JsonValue[] {
  return [
    { type: "focus", targetNodeId: 2, focused: true, stateBefore: initial, stateAfter: initial },
    { type: "input", targetNodeId: 2, stateBefore: initial, stateAfter: initial },
    { type: "keydown", targetNodeId: 2, key: "Shift", stateBefore: initial, stateAfter: shifted },
    { type: "keyup", targetNodeId: 2, key: "Shift", stateBefore: shifted, stateAfter: shifted },
    { type: "click", targetNodeId: 4, stateBefore: shifted, stateAfter: expected },
    { type: "submit", targetNodeId: 3, stateBefore: shifted, stateAfter: expected },
  ];
}
