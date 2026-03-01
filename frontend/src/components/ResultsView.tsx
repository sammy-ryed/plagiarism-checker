"use client";

import { useState } from "react";
import { CheckResponse } from "@/types";
import ScoreGauge from "./ScoreGauge";
import HighlightedText from "./HighlightedText";
import SourceList from "./SourceList";
import clsx from "clsx";

interface Props {
  result: CheckResponse;
  onReset: () => void;
}

type Tab = "overview" | "sentences" | "sources";

export default function ResultsView({ result, onReset }: Props) {
  const [activeTab, setActiveTab] = useState<Tab>("overview");
  const [downloading, setDownloading] = useState(false);

  const handleDownloadPDF = async () => {
    setDownloading(true);
    try {
      const API_URL =
        process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
      const url = `${API_URL}/api/report/${result.report_id}`;
      const response = await fetch(url);
      if (!response.ok) throw new Error("Failed to download report");
      const blob = await response.blob();
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = `plagiarism_report_${result.report_id.slice(0, 8)}.pdf`;
      a.click();
      URL.revokeObjectURL(a.href);
    } catch {
      // Fallback: generate locally with jsPDF
      await generateLocalPDF(result);
    } finally {
      setDownloading(false);
    }
  };

  const highCount = result.sentences.filter((s) => s.severity === "high").length;
  const medCount = result.sentences.filter((s) => s.severity === "medium").length;
  const lowCount = result.sentences.filter((s) => s.severity === "low").length;

  return (
    <div className="animate-slide-up">
      {/* Top bar */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 mb-6">
        <div>
          <h2 className="text-xl font-bold text-navy-900">Results</h2>
          <p className="text-sm text-slate-500 mt-0.5">
            {result.mode === "deep" ? "Deep Check" : "Quick Check"} ·{" "}
            {result.sentence_count} sentences · {result.paragraph_count} paragraphs ·{" "}
            {(result.processing_time_ms / 1000).toFixed(1)}s
          </p>
        </div>
        <div className="flex gap-2">
          <button onClick={onReset} className="btn-secondary">
            <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M11 17l-5-5m0 0l5-5m-5 5h12" />
            </svg>
            New Check
          </button>
          <button
            onClick={handleDownloadPDF}
            disabled={downloading}
            className="btn-primary"
          >
            {downloading ? (
              <svg className="animate-spin h-4 w-4" fill="none" viewBox="0 0 24 24">
                <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8z" />
              </svg>
            ) : (
              <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4" />
              </svg>
            )}
            Download Report
          </button>
        </div>
      </div>

      {/* Score + stats row */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-6">
        {/* Gauge */}
        <div className="card p-6 flex flex-col items-center md:col-span-1">
          <ScoreGauge score={result.overall_score} />
        </div>

        {/* Stats */}
        <div className="card p-6 md:col-span-2 grid grid-cols-2 sm:grid-cols-2 gap-4">
          <StatCard
            label="High Similarity"
            value={highCount}
            sub="sentences"
            color="red"
          />
          <StatCard
            label="Moderate Similarity"
            value={medCount}
            sub="sentences"
            color="yellow"
          />
          <StatCard
            label="Original Sentences"
            value={lowCount}
            sub="sentences"
            color="green"
          />
          <StatCard
            label="Sources Found"
            value={result.sources.length}
            sub="references"
            color="blue"
          />
        </div>
      </div>

      {/* Tabs */}
      <div className="mb-4 border-b border-slate-200">
        <div className="flex gap-1">
          {(["overview", "sentences", "sources"] as Tab[]).map((tab) => (
            <button
              key={tab}
              onClick={() => setActiveTab(tab)}
              className={clsx(
                "px-4 py-2.5 text-sm font-medium capitalize transition-colors border-b-2 -mb-px",
                activeTab === tab
                  ? "border-navy-600 text-navy-700"
                  : "border-transparent text-slate-500 hover:text-slate-700"
              )}
            >
              {tab}
              {tab === "sources" && result.sources.length > 0 && (
                <span className="ml-1.5 rounded-full bg-slate-100 px-1.5 py-0.5 text-xs text-slate-500">
                  {result.sources.length}
                </span>
              )}
            </button>
          ))}
        </div>
      </div>

      {/* Tab content */}
      <div className="card p-6">
        {activeTab === "overview" && (
          <div>
            <h3 className="text-sm font-semibold text-slate-700 mb-3">
              Highlighted Text
            </h3>
            <HighlightedText
              sentences={result.sentences}
              sources={result.sources}
            />
          </div>
        )}

        {activeTab === "sentences" && (
          <div>
            <h3 className="text-sm font-semibold text-slate-700 mb-4">
              Sentence-Level Breakdown
            </h3>
            <div className="space-y-2">
              {result.sentences.map((sent, i) => (
                <div
                  key={i}
                  className={clsx(
                    "flex items-start gap-3 rounded-lg p-3 text-sm",
                    sent.severity === "high" && "bg-red-50 border border-red-100",
                    sent.severity === "medium" && "bg-yellow-50 border border-yellow-100",
                    sent.severity === "low" && "bg-white border border-slate-100"
                  )}
                >
                  <span
                    className={clsx(
                      "mt-0.5 flex h-5 w-12 shrink-0 items-center justify-center rounded-full text-xs font-bold",
                      sent.severity === "high" && "bg-red-200 text-red-800",
                      sent.severity === "medium" && "bg-yellow-200 text-yellow-800",
                      sent.severity === "low" && "bg-green-100 text-green-800"
                    )}
                  >
                    {sent.score.toFixed(0)}%
                  </span>
                  <p className="flex-1 text-slate-700 leading-relaxed">
                    {sent.text}
                  </p>
                </div>
              ))}
            </div>
          </div>
        )}

        {activeTab === "sources" && (
          <div>
            <h3 className="text-sm font-semibold text-slate-700 mb-4">
              Matched Sources
            </h3>
            <SourceList sources={result.sources} />
          </div>
        )}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Stat card sub-component
// ---------------------------------------------------------------------------
function StatCard({
  label,
  value,
  sub,
  color,
}: {
  label: string;
  value: number;
  sub: string;
  color: "red" | "yellow" | "green" | "blue";
}) {
  const colorMap = {
    red: "bg-red-50 text-red-700",
    yellow: "bg-yellow-50 text-yellow-700",
    green: "bg-green-50 text-green-700",
    blue: "bg-navy-50 text-navy-700",
  };

  return (
    <div className={clsx("rounded-xl p-4", colorMap[color])}>
      <p className="text-2xl font-extrabold">{value}</p>
      <p className="text-xs font-medium opacity-70 mt-0.5">{sub}</p>
      <p className="text-xs font-semibold mt-1">{label}</p>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Client-side PDF generation fallback (jsPDF)
// ---------------------------------------------------------------------------
async function generateLocalPDF(result: CheckResponse) {
  try {
    const { jsPDF } = await import("jspdf");
    const autoTable = (await import("jspdf-autotable")).default;

    const doc = new jsPDF({ orientation: "portrait", unit: "mm", format: "a4" });

    // Header
    doc.setFontSize(18);
    doc.setTextColor(30, 32, 105);
    doc.text("Plagiarism Check Report", 20, 20);

    doc.setFontSize(10);
    doc.setTextColor(100);
    doc.text(
      `Overall Similarity Score: ${result.overall_score.toFixed(1)}%  |  Mode: ${result.mode === "deep" ? "Deep" : "Quick"} Check`,
      20,
      30
    );
    doc.text(
      `Sentences: ${result.sentence_count}  |  Paragraphs: ${result.paragraph_count}  |  Sources: ${result.sources.length}`,
      20,
      36
    );

    // Sources table
    if (result.sources.length > 0) {
      doc.setFontSize(12);
      doc.setTextColor(30, 32, 105);
      doc.text("Matched Sources", 20, 48);

      autoTable(doc, {
        startY: 52,
        head: [["#", "Source", "Type", "Similarity"]],
        body: result.sources.slice(0, 15).map((src, i) => [
          i + 1,
          (src.title || "Unknown").slice(0, 60),
          src.source_type.replace("_", " "),
          `${src.max_similarity.toFixed(1)}%`,
        ]),
        headStyles: { fillColor: [30, 32, 105] },
        theme: "striped",
        styles: { fontSize: 8 },
      });
    }

    // Sentence breakdown
    const currentY = (doc as any).lastAutoTable?.finalY ?? 100;
    doc.setFontSize(12);
    doc.setTextColor(30, 32, 105);
    doc.text("Sentence Breakdown", 20, currentY + 10);

    autoTable(doc, {
      startY: currentY + 14,
      head: [["Score", "Severity", "Sentence"]],
      body: result.sentences.slice(0, 40).map((s) => [
        `${s.score.toFixed(1)}%`,
        s.severity,
        s.text.slice(0, 100),
      ]),
      headStyles: { fillColor: [30, 32, 105] },
      theme: "striped",
      styles: { fontSize: 7 },
    });

    doc.save(`plagiarism_report_${result.report_id.slice(0, 8)}.pdf`);
  } catch (err) {
    console.error("PDF generation failed", err);
    alert("Could not generate PDF. Please try the download button again.");
  }
}
