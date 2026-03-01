"use client";

import { useState } from "react";
import { SentenceResult, SourceResult } from "@/types";
import clsx from "clsx";

interface Props {
  sentences: SentenceResult[];
  sources: SourceResult[];
}

interface TooltipState {
  visible: boolean;
  x: number;
  y: number;
  sentence: SentenceResult | null;
}

export default function HighlightedText({ sentences, sources }: Props) {
  const [tooltip, setTooltip] = useState<TooltipState>({
    visible: false,
    x: 0,
    y: 0,
    sentence: null,
  });

  const getSource = (idx: number): SourceResult | null => {
    if (idx < 0 || idx >= sources.length) return null;
    return sources.find((s) => s.index === idx) ?? null;
  };

  const handleMouseEnter = (
    e: React.MouseEvent<HTMLSpanElement>,
    sent: SentenceResult
  ) => {
    if (sent.severity === "low") return;
    const rect = (e.target as HTMLElement).getBoundingClientRect();
    setTooltip({
      visible: true,
      x: rect.left + window.scrollX,
      y: rect.bottom + window.scrollY + 8,
      sentence: sent,
    });
  };

  const handleMouseLeave = () => {
    setTooltip((t) => ({ ...t, visible: false }));
  };

  return (
    <div className="relative">
      <div className="leading-relaxed text-sm text-slate-700 space-y-0.5">
        {sentences.map((sent, i) => (
          <span key={i}>
            <span
              onMouseEnter={(e) => handleMouseEnter(e, sent)}
              onMouseLeave={handleMouseLeave}
              className={clsx(
                "inline",
                sent.severity === "high" && "highlight-high",
                sent.severity === "medium" && "highlight-medium",
                sent.severity === "low" && ""
              )}
            >
              {sent.text}
            </span>{" "}
          </span>
        ))}
      </div>

      {/* Tooltip */}
      {tooltip.visible && tooltip.sentence && (
        <div
          className="fixed z-50 max-w-xs rounded-xl border border-slate-200 bg-white p-3 shadow-xl text-xs animate-fade-in"
          style={{ left: Math.min(tooltip.x, window.innerWidth - 320), top: tooltip.y }}
          onMouseEnter={() => setTooltip((t) => ({ ...t, visible: true }))}
          onMouseLeave={handleMouseLeave}
        >
          <div className="flex items-center gap-1.5 mb-2">
            <span
              className={clsx(
                "inline-block h-2 w-2 rounded-full",
                tooltip.sentence.severity === "high" ? "bg-red-500" : "bg-yellow-400"
              )}
            />
            <span className="font-semibold text-slate-700">
              {tooltip.sentence.score.toFixed(1)}% similarity
            </span>
          </div>
          {(() => {
            const src = getSource(tooltip.sentence.source_index);
            if (!src) return <p className="text-slate-400">No source found.</p>;
            return (
              <>
                <p className="font-medium text-slate-800 mb-1 line-clamp-2">{src.title}</p>
                <p className="text-slate-400 capitalize">
                  {src.source_type.replace("_", " ")}
                </p>
                {src.url && (
                  <a
                    href={src.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="mt-1 block truncate text-navy-600 hover:underline"
                  >
                    {src.url}
                  </a>
                )}
                <div className="mt-2 grid grid-cols-2 gap-x-3 gap-y-0.5 text-slate-500">
                  <span>Semantic: {(tooltip.sentence.semantic ?? 0).toFixed(1)}%</span>
                  <span>Contain: {tooltip.sentence.containment.toFixed(1)}%</span>
                  <span>Cosine: {tooltip.sentence.cosine.toFixed(1)}%</span>
                  <span>N-gram: {tooltip.sentence.jaccard.toFixed(1)}%</span>
                  <span>Char: {tooltip.sentence.char_ngram.toFixed(1)}%</span>
                </div>
              </>
            );
          })()}
        </div>
      )}

      {/* Legend */}
      <div className="mt-4 flex flex-wrap gap-4 text-xs text-slate-500">
        <span className="flex items-center gap-1.5">
          <span className="inline-block h-3 w-6 rounded bg-red-200" />
          High similarity (&ge;60%)
        </span>
        <span className="flex items-center gap-1.5">
          <span className="inline-block h-3 w-6 rounded bg-yellow-200" />
          Moderate similarity (30–60%)
        </span>
        <span className="flex items-center gap-1.5">
          <span className="inline-block h-3 w-6 rounded bg-white border border-slate-200" />
          Original (&lt;30%)
        </span>
        <span className="text-navy-600">Hover highlighted text for source details</span>
      </div>
    </div>
  );
}
