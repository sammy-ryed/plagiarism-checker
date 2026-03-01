// Shared TypeScript types for the plagiarism checker

export interface SentenceResult {
  text: string;
  score: number;
  cosine: number;
  containment: number;
  jaccard: number;
  char_ngram: number;
  semantic: number;
  source_index: number;
  severity: "low" | "medium" | "high";
}

export interface ParagraphResult {
  text: string;
  score: number;
  source_index: number;
  severity: "low" | "medium" | "high";
}

export interface SourceResult {
  index: number;
  title: string;
  url: string;
  source_type: string;
  max_similarity: number;
  doi?: string;
}

export interface CheckResponse {
  report_id: string;
  overall_score: number;
  sentence_count: number;
  paragraph_count: number;
  sentences: SentenceResult[];
  paragraphs: ParagraphResult[];
  sources: SourceResult[];
  processing_time_ms: number;
  mode: "deep" | "quick";
}

export type CheckMode = "deep" | "quick";
export type InputMode = "text" | "file";
