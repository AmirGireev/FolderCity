// Shows the code of the selected file with syntax colors, a function list, line highlighting and marked problem lines.
"use client";

import { basicSetup } from "codemirror";
import { oneDark } from "@codemirror/theme-one-dark";
import { EditorState } from "@codemirror/state";
import { EditorView } from "@codemirror/view";
import { useEffect, useMemo, useRef, type CSSProperties, type PointerEvent as ReactPointerEvent } from "react";
import { trackDrag } from "../../src/city/drag";
import { useLayoutStore } from "../../src/city/layoutStore";
import { clampCodePanelHeight, clampCodePanelWidth } from "../../src/city/paneLayout";
import { scrollTopToCenter } from "../../src/city/scroll";
import { clampRange, highlightField, languageExtension, languageNameFor, problemExtension, setHighlight } from "../../src/city/codeHighlight";
import { useCityStore } from "../../src/city/store";
import { isFileNode } from "../../src/city/tree";

function CodeEditor({ path, content }: { path: string; content: string }) {
  const host = useRef<HTMLDivElement>(null);
  const view = useRef<EditorView | null>(null);
  const highlight = useCityStore((state) => (state.highlight?.fileId === path ? state.highlight : null));
  const findings = useCityStore((state) => state.city?.findings);
  const problems = useMemo(
    () => (findings ?? []).filter((finding) => finding.fileId === path).map(({ line, severity }) => ({ line, severity })),
    [findings, path],
  );

  useEffect(() => {
    if (!host.current) return;
    const editor = new EditorView({
      parent: host.current,
      state: EditorState.create({
        doc: content,
        extensions: [
          basicSetup,
          oneDark,
          languageExtension(path),
          highlightField,
          problemExtension(content, problems),
          EditorState.readOnly.of(true),
          EditorView.editable.of(false),
        ],
      }),
    });
    view.current = editor;
    return () => {
      editor.destroy();
      view.current = null;
    };
  }, [path, content, problems]);

  useEffect(() => {
    const editor = view.current;
    if (!editor) return;
    const range = highlight ? clampRange(highlight.startLine, highlight.endLine, editor.state.doc.lines) : null;
    editor.dispatch({ effects: setHighlight.of(range) });
    if (!range) return;
    const frame = requestAnimationFrame(() => {
      const block = editor.lineBlockAt(editor.state.doc.line(range.startLine).from);
      editor.scrollDOM.scrollTop = scrollTopToCenter(editor.scrollDOM.clientHeight, block.top, block.height);
    });
    return () => cancelAnimationFrame(frame);
  }, [highlight, path, content, problems]);

  return <div className="code-editor" ref={host} data-testid="code-editor" />;
}

export function CodeViewer({ height, style }: { height?: number; style?: CSSProperties }) {
  const node = useCityStore((state) => (state.selectedId ? state.nodesById.get(state.selectedId) : undefined));
  const symbols = useCityStore((state) => state.city?.symbols);
  const contents = useCityStore((state) => state.contents);
  const highlightLines = useCityStore((state) => state.highlightLines);
  const closeCode = useCityStore((state) => state.closeCode);
  const showCode = useCityStore((state) => state.showCodeOnClick && state.codeShown);
  const fullscreen = useCityStore((state) => state.fullscreen);
  const minimized = useLayoutStore((state) => state.codeMinimized);
  const panelWidth = useLayoutStore((state) => state.codeWidth);
  const panelHeight = useLayoutStore((state) => state.codeHeight);
  const sidebarOffset = useLayoutStore((state) => (state.sidebarHidden ? 35 : state.sidebarWidth));
  const setMinimized = useLayoutStore((state) => state.setCodeMinimized);
  const setPanelWidth = useLayoutStore((state) => state.setCodeWidth);
  const setPanelHeight = useLayoutStore((state) => state.setCodeHeight);
  const frame = useRef<HTMLElement>(null);

  const fileSymbols = useMemo(
    () => (node && symbols ? symbols.filter((symbol) => symbol.fileId === node.id) : []),
    [node, symbols],
  );

  if (!showCode || !node || !isFileNode(node)) return null;
  const content = contents.get(node.id);

  function resizeHeight(event: ReactPointerEvent<HTMLDivElement>) {
    const start = frame.current?.offsetHeight ?? 0;
    trackDrag(event, (_dx, dy) => setPanelHeight(clampCodePanelHeight(start + dy)));
  }

  function resizeWidth(event: ReactPointerEvent<HTMLDivElement>) {
    const start = frame.current?.offsetWidth ?? 0;
    trackDrag(event, (dx) => setPanelWidth(clampCodePanelWidth(start - dx, window.innerWidth - sidebarOffset - 48)));
  }

  const frameStyle: CSSProperties = fullscreen
    ? { width: `min(${panelWidth}px, calc(100vw - ${sidebarOffset}px - 3rem))` }
    : { ...style, height: minimized ? undefined : (panelHeight ?? height) };

  return (
    <section
      ref={frame}
      className={`code-viewer${minimized ? " minimized" : ""}`}
      data-testid="code-viewer"
      style={frameStyle}
    >
      <header>
        <strong>{node.path}</strong>
        <small>{languageNameFor(node.path)}</small>
        {fileSymbols.length > 0 && (
          <select
            aria-label="Jump to function or class"
            value=""
            onChange={(event) => {
              const symbol = fileSymbols.find((item) => item.id === event.target.value);
              if (symbol) highlightLines(node.id, symbol.startLine, symbol.endLine);
            }}
          >
            <option value="">Jump to… ({fileSymbols.length})</option>
            {fileSymbols.map((symbol) => (
              <option key={symbol.id} value={symbol.id}>
                {symbol.kind} {symbol.name} (lines {symbol.startLine}–{symbol.endLine})
              </option>
            ))}
          </select>
        )}
        <button
          type="button"
          className="btn small"
          aria-label={minimized ? "Expand code" : "Minimize code"}
          onClick={() => setMinimized(!minimized)}
        >
          {minimized ? "▾" : "–"}
        </button>
        <button type="button" className="btn small" onClick={closeCode}>
          Close
        </button>
      </header>
      {!minimized &&
        (typeof content === "string" ? (
          <CodeEditor path={node.path} content={content} />
        ) : (
          <p className="code-empty">No preview available (binary file, too large, or content not loaded).</p>
        ))}
      {!minimized && fullscreen && (
        <div className="panel-grip code-grip-left" role="separator" aria-label="Resize code width" onPointerDown={resizeWidth} />
      )}
      {!minimized && !fullscreen && (
        <div className="panel-grip code-grip-bottom" role="separator" aria-label="Resize code height" onPointerDown={resizeHeight} />
      )}
    </section>
  );
}
