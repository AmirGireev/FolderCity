// Tests that answers are split into text and code tags without backticks, and that tags link to references.
import { describe, expect, it } from "vitest";
import { findReference, splitAnswer } from "../src/chat/answerText";

const main = { file: "src/main.py", startLine: 3, endLine: 9 };
const util = { file: "src/util.py", startLine: 1, endLine: 1 };

describe("splitAnswer", () => {
  it("returns plain text as one part", () => {
    expect(splitAnswer("Nothing special here.", [])).toEqual([{ kind: "text", text: "Nothing special here." }]);
  });

  it("turns backtick spans into code tags and drops the backticks", () => {
    expect(splitAnswer("The file `src/main.py` starts the app.", [])).toEqual([
      { kind: "text", text: "The file " },
      { kind: "code", text: "src/main.py", reference: undefined },
      { kind: "text", text: " starts the app." },
    ]);
  });

  it("links a tag to the reference with the same path", () => {
    const parts = splitAnswer("See `src/main.py`.", [util, main]);
    expect(parts[1]).toEqual({ kind: "code", text: "src/main.py", reference: main });
  });

  it("links a tag that names only the end of the path", () => {
    expect(findReference("main.py", [main, util])).toBe(main);
  });

  it("does not link a short name that fits two different files", () => {
    expect(findReference("main.py", [main, { file: "tools/main.py", startLine: 1, endLine: 1 }])).toBeUndefined();
  });

  it("does not link a file that is not a reference", () => {
    expect(findReference("other.py", [main])).toBeUndefined();
  });

  it("handles several tags and removes stray backticks", () => {
    const parts = splitAnswer("`a.py` and `b.py` use ``` alone", []);
    expect(parts.filter((p) => p.kind === "code").map((p) => p.text)).toEqual(["a.py", "b.py"]);
    expect(parts.map((p) => p.text).join("")).not.toContain("`");
  });

  it("keeps html-like text as plain text", () => {
    expect(splitAnswer("<img src=x onerror=alert(1)> `<b>`", [])).toEqual([
      { kind: "text", text: "<img src=x onerror=alert(1)> " },
      { kind: "code", text: "<b>", reference: undefined },
    ]);
  });
});
