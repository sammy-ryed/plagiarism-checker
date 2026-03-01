"use client";

import { SourceResult } from "@/types";
import clsx from "clsx";

interface Props {
  sources: SourceResult[];
}

const SOURCE_ICONS: Record<string, React.ReactNode> = {
  semantic_scholar: (
    <svg className="h-4 w-4" fill="currentColor" viewBox="0 0 20 20">
      <path d="M9 4.804A7.968 7.968 0 005.5 4c-1.255 0-2.443.29-3.5.804v10A7.969 7.969 0 015.5 14c1.669 0 3.218.51 4.5 1.385A7.962 7.962 0 0114.5 14c1.255 0 2.443.29 3.5.804v-10A7.968 7.968 0 0014.5 4c-1.255 0-2.443.29-3.5.804V12a1 1 0 11-2 0V4.804z" />
    </svg>
  ),
  crossref: (
    <svg className="h-4 w-4" fill="currentColor" viewBox="0 0 20 20">
      <path fillRule="evenodd" d="M12.586 4.586a2 2 0 112.828 2.828l-3 3a2 2 0 01-2.828 0 1 1 0 00-1.414 1.414 4 4 0 005.656 0l3-3a4 4 0 00-5.656-5.656l-1.5 1.5a1 1 0 101.414 1.414l1.5-1.5zm-5 5a2 2 0 012.828 0 1 1 0 101.414-1.414 4 4 0 00-5.656 0l-3 3a4 4 0 105.656 5.656l1.5-1.5a1 1 0 10-1.414-1.414l-1.5 1.5a2 2 0 11-2.828-2.828l3-3z" clipRule="evenodd" />
    </svg>
  ),
  wikipedia: (
    <svg className="h-4 w-4" fill="currentColor" viewBox="0 0 20 20">
      <path fillRule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zM4.332 8.027a6.012 6.012 0 011.912-2.706C6.512 5.73 6.974 6 7.5 6A1.5 1.5 0 019 7.5V8a2 2 0 004 0 2 2 0 011.523-1.943A5.977 5.977 0 0116 10c0 .34-.028.675-.083 1H15a2 2 0 00-2 2v2.197A5.973 5.973 0 0110 16v-2a2 2 0 00-2-2 2 2 0 01-2-2 2 2 0 00-1.668-1.973z" clipRule="evenodd" />
    </svg>
  ),
};

function getSourceLabel(type: string): string {
  switch (type) {
    case "semantic_scholar":
      return "Semantic Scholar";
    case "crossref":
      return "CrossRef";
    case "wikipedia":
      return "Wikipedia";
    default:
      return type;
  }
}

function scoreColor(score: number) {
  if (score >= 60) return "text-red-600 bg-red-50";
  if (score >= 30) return "text-yellow-700 bg-yellow-50";
  return "text-green-700 bg-green-50";
}

export default function SourceList({ sources }: Props) {
  if (!sources.length) {
    return (
      <div className="rounded-xl border border-slate-200 bg-slate-50 p-6 text-center text-sm text-slate-400">
        No external sources found. Try using Deep Check mode to query academic
        databases.
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {sources.map((src, i) => (
        <div
          key={i}
          className="flex items-start gap-4 rounded-xl border border-slate-200 bg-white p-4 hover:border-slate-300 transition-colors"
        >
          {/* Rank */}
          <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-slate-100 text-xs font-bold text-slate-500">
            {i + 1}
          </span>

          {/* Info */}
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-2 mb-1">
              {/* Source type badge */}
              <span className="inline-flex items-center gap-1 rounded-full border border-slate-200 bg-white px-2 py-0.5 text-xs font-medium text-slate-600">
                {SOURCE_ICONS[src.source_type] ?? null}
                {getSourceLabel(src.source_type)}
              </span>
              {src.doi && (
                <span className="text-xs text-slate-400">DOI: {src.doi}</span>
              )}
            </div>
            <p className="text-sm font-semibold text-slate-800 line-clamp-2">
              {src.title || "Untitled"}
            </p>
            {src.url && (
              <a
                href={src.url}
                target="_blank"
                rel="noopener noreferrer"
                className="mt-0.5 block truncate text-xs text-navy-600 hover:underline"
              >
                {src.url}
              </a>
            )}
          </div>

          {/* Score */}
          <div
            className={clsx(
              "flex shrink-0 flex-col items-center rounded-lg px-3 py-2",
              scoreColor(src.max_similarity)
            )}
          >
            <span className="text-xl font-extrabold leading-none">
              {src.max_similarity.toFixed(0)}
              <span className="text-xs font-normal">%</span>
            </span>
            <span className="text-xs font-medium opacity-70">match</span>
          </div>
        </div>
      ))}
    </div>
  );
}
