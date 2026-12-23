import type { Metadata } from "next";
import type { ReactNode } from "react";

import "./globals.css";

export const metadata: Metadata = {
  title: "AI Daily Brief — 매일 아침 3줄로 읽는 핵심 기술 뉴스",
  description:
    "로그인 없이 30초 안에 최신 AI·개발 기술 뉴스를 3줄 요약과 감성 배지로 확인하는 데일리 브리핑 라운지",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="ko" suppressHydrationWarning>
      <body className="antialiased">{children}</body>
    </html>
  );
}
