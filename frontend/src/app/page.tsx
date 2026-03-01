"use client";

import { useState } from "react";
import axios from "axios";
import UploadZone from "@/components/UploadZone";
import ResultsView from "@/components/ResultsView";
import { CheckResponse, CheckMode } from "@/types";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export default function Home() {
  const [text, setText] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [inputMode, setInputMode] = useState<"text" | "file">("text");
  const [checkMode, setCheckMode] = useState<CheckMode>("deep");
  const [loading, setLoading] = useState(false);
  const [progress, setProgress] = useState(0);
  const [result, setResult] = useState<CheckResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleCheck = async () => {
    setError(null);
    setResult(null);
    setLoading(true);
    setProgress(10);

    try {
      // Simulate progress ticks
      const progressInterval = setInterval(() => {
        setProgress((p) => Math.min(p + Math.random() * 15, 85));
      }, 600);

      let response;
      if (inputMode === "text") {
        if (text.trim().length < 50) {
          setError("Please enter at least 50 characters of text.");
          clearInterval(progressInterval);
          setLoading(false);
          setProgress(0);
          return;
        }
        response = await axios.post<CheckResponse>(`${API_URL}/api/check`, {
          text: text.trim(),
          deep_check: checkMode === "deep",
        });
      } else {
        if (!file) {
          setError("Please select a file to upload.");
          clearInterval(progressInterval);
          setLoading(false);
          setProgress(0);
          return;
        }
        const formData = new FormData();
        formData.append("file", file);
        formData.append("deep_check", String(checkMode === "deep"));
        response = await axios.post<CheckResponse>(
          `${API_URL}/api/check/file`,
          formData,
          { headers: { "Content-Type": "multipart/form-data" } }
        );
      }

      clearInterval(progressInterval);
      setProgress(100);
      setTimeout(() => {
        setResult(response.data);
        setLoading(false);
        setProgress(0);
      }, 400);
    } catch (err: any) {
      setLoading(false);
      setProgress(0);
      const msg =
        err?.response?.data?.detail ||
        err?.message ||
        "An error occurred. Please check that the backend is running.";
      setError(typeof msg === "string" ? msg : JSON.stringify(msg));
    }
  };

  const handleReset = () => {
    setResult(null);
    setError(null);
    setText("");
    setFile(null);
    setProgress(0);
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-50 via-white to-navy-50">
      {/* Header */}
      <header className="border-b border-slate-200 bg-white/80 backdrop-blur-sm sticky top-0 z-40">
        <div className="mx-auto max-w-6xl px-4 sm:px-6 lg:px-8">
          <div className="flex h-16 items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-navy-700">
                <svg
                  className="h-5 w-5 text-white"
                  fill="none"
                  viewBox="0 0 24 24"
                  stroke="currentColor"
                  strokeWidth={2}
                >
                  <path
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z"
                  />
                </svg>
              </div>
              <div>
                <h1 className="text-base font-bold text-navy-900">
                  PlagiarismCheck
                </h1>
                <p className="text-xs text-slate-500">
                  Free &amp; Open Source
                </p>
              </div>
            </div>
            <div className="flex items-center gap-3">
              <a
                href="https://github.com"
                target="_blank"
                rel="noopener noreferrer"
                className="text-sm text-slate-500 hover:text-slate-800 transition-colors"
              >
                GitHub
              </a>
              <span className="inline-flex items-center rounded-full bg-green-100 px-2 py-0.5 text-xs font-medium text-green-700">
                Free to use
              </span>
            </div>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-4 sm:px-6 lg:px-8 py-8">
        {!result ? (
          <>
            {/* Hero */}
            <div className="text-center mb-10">
              <h2 className="text-3xl sm:text-4xl font-extrabold text-navy-900 mb-3">
                Academic Plagiarism Checker
              </h2>
              <p className="text-slate-500 text-base max-w-xl mx-auto">
                Paste your text or upload a PDF/DOCX. Get instant similarity
                scores powered by TF-IDF and n-gram analysis — no sign-up
                required.
              </p>
            </div>

            {/* Input toggle */}
            <div className="card p-6 mb-6">
              {/* Mode switcher: text vs file */}
              <div className="flex gap-2 mb-5 p-1 bg-slate-100 rounded-lg w-fit">
                <button
                  onClick={() => setInputMode("text")}
                  className={`px-4 py-1.5 text-sm font-medium rounded-md transition-all ${
                    inputMode === "text"
                      ? "bg-white shadow text-navy-800"
                      : "text-slate-500 hover:text-slate-700"
                  }`}
                >
                  Paste Text
                </button>
                <button
                  onClick={() => setInputMode("file")}
                  className={`px-4 py-1.5 text-sm font-medium rounded-md transition-all ${
                    inputMode === "file"
                      ? "bg-white shadow text-navy-800"
                      : "text-slate-500 hover:text-slate-700"
                  }`}
                >
                  Upload File
                </button>
              </div>

              {inputMode === "text" ? (
                <textarea
                  className="w-full h-52 rounded-xl border border-slate-200 p-4 text-sm text-slate-700 placeholder-slate-400 resize-none focus:outline-none focus:ring-2 focus:ring-navy-500 focus:border-transparent transition"
                  placeholder="Paste your essay, research paper, or any text here (minimum 50 characters)…"
                  value={text}
                  onChange={(e) => setText(e.target.value)}
                />
              ) : (
                <UploadZone file={file} onFileSelect={setFile} />
              )}

              {/* Word count */}
              {inputMode === "text" && text && (
                <p className="mt-2 text-xs text-slate-400 text-right">
                  {text.split(/\s+/).filter(Boolean).length} words ·{" "}
                  {text.length} characters
                </p>
              )}
            </div>

            {/* Check mode toggle */}
            <div className="card p-5 mb-6">
              <p className="text-sm font-semibold text-slate-700 mb-3">
                Check Mode
              </p>
              <div className="flex flex-col sm:flex-row gap-3">
                <label
                  className={`flex flex-1 cursor-pointer items-start gap-3 rounded-xl border p-4 transition-all ${
                    checkMode === "deep"
                      ? "border-navy-400 bg-navy-50"
                      : "border-slate-200 hover:border-slate-300"
                  }`}
                >
                  <input
                    type="radio"
                    name="checkMode"
                    value="deep"
                    checked={checkMode === "deep"}
                    onChange={() => setCheckMode("deep")}
                    className="mt-0.5 accent-navy-700"
                  />
                  <div>
                    <p className="text-sm font-medium text-slate-800">
                      Deep Check
                    </p>
                    <p className="text-xs text-slate-500 mt-0.5">
                      Queries Semantic Scholar, CrossRef &amp; Wikipedia APIs.
                      More thorough, requires internet, ~10–30 seconds.
                    </p>
                  </div>
                </label>
                <label
                  className={`flex flex-1 cursor-pointer items-start gap-3 rounded-xl border p-4 transition-all ${
                    checkMode === "quick"
                      ? "border-navy-400 bg-navy-50"
                      : "border-slate-200 hover:border-slate-300"
                  }`}
                >
                  <input
                    type="radio"
                    name="checkMode"
                    value="quick"
                    checked={checkMode === "quick"}
                    onChange={() => setCheckMode("quick")}
                    className="mt-0.5 accent-navy-700"
                  />
                  <div>
                    <p className="text-sm font-medium text-slate-800">
                      Quick Check
                    </p>
                    <p className="text-xs text-slate-500 mt-0.5">
                      Local similarity analysis only (TF-IDF + n-gram). Works
                      fully offline, instant results.
                    </p>
                  </div>
                </label>
              </div>
            </div>

            {/* Error */}
            {error && (
              <div className="mb-5 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
                <strong>Error:</strong> {error}
              </div>
            )}

            {/* Progress bar */}
            {loading && (
              <div className="mb-5">
                <div className="flex justify-between text-xs text-slate-500 mb-1.5">
                  <span>
                    {checkMode === "deep"
                      ? "Querying academic databases…"
                      : "Analysing text…"}
                  </span>
                  <span>{Math.round(progress)}%</span>
                </div>
                <div className="h-2 rounded-full bg-slate-200 overflow-hidden">
                  <div
                    className="h-full rounded-full bg-navy-600 transition-all duration-500"
                    style={{ width: `${progress}%` }}
                  />
                </div>
              </div>
            )}

            {/* Submit */}
            <button
              onClick={handleCheck}
              disabled={loading}
              className="btn-primary w-full justify-center py-3 text-base"
            >
              {loading ? (
                <>
                  <svg
                    className="animate-spin h-4 w-4"
                    fill="none"
                    viewBox="0 0 24 24"
                  >
                    <circle
                      className="opacity-25"
                      cx="12"
                      cy="12"
                      r="10"
                      stroke="currentColor"
                      strokeWidth="4"
                    />
                    <path
                      className="opacity-75"
                      fill="currentColor"
                      d="M4 12a8 8 0 018-8v8z"
                    />
                  </svg>
                  Checking…
                </>
              ) : (
                <>
                  <svg
                    className="h-4 w-4"
                    fill="none"
                    viewBox="0 0 24 24"
                    stroke="currentColor"
                    strokeWidth={2}
                  >
                    <path
                      strokeLinecap="round"
                      strokeLinejoin="round"
                      d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z"
                    />
                  </svg>
                  Check for Plagiarism
                </>
              )}
            </button>
          </>
        ) : (
          <ResultsView result={result} onReset={handleReset} />
        )}
      </main>

      {/* Footer */}
      <footer className="mt-16 border-t border-slate-200 py-8 text-center text-sm text-slate-400">
        <p>
          PlagiarismCheck is open-source and completely free.{" "}
          <a
            href="https://github.com"
            className="text-navy-600 hover:underline"
          >
            Contribute on GitHub
          </a>
          .
        </p>
        <p className="mt-1">
          Uses TF-IDF + n-gram similarity engine · Semantic Scholar · CrossRef ·
          Wikipedia
        </p>
      </footer>
    </div>
  );
}
