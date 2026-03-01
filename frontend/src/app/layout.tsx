import type { Metadata } from "next";
import { Inter } from "next/font/google";
import "./globals.css";

const inter = Inter({ subsets: ["latin"] });

export const metadata: Metadata = {
  title: "PlagiarismCheck — Free Academic Plagiarism Checker",
  description:
    "Free, open-source plagiarism checker for academic papers. Upload PDF or paste text and get instant similarity scores powered by TF-IDF and n-gram analysis.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body className={inter.className}>{children}</body>
    </html>
  );
}
