import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Legal RAG — Indian Criminal Law & Data Protection",
  description:
    "Ask questions about the Bharatiya Nyaya Sanhita, Bharatiya Nagarik Suraksha Sanhita, Bharatiya Sakshya Adhiniyam, and the Digital Personal Data Protection Act 2023. Legal information, not legal advice.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className="h-full antialiased">
      <body className="min-h-full flex flex-col">{children}</body>
    </html>
  );
}
