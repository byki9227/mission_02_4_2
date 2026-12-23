import type { Metadata, Viewport } from "next";
import type { ReactNode } from "react";

import "./globals.css";

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  viewportFit: "cover",
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#ffffff" },
    { media: "(prefers-color-scheme: dark)", color: "#020617" },
  ],
};

export const metadata: Metadata = {
  title: "AI Daily Brief — 매일 아침 3줄로 읽는 핵심 기술 뉴스",
  description:
    "로그인 없이 30초 안에 최신 AI·개발 기술 뉴스를 3줄 요약과 감성 배지로 확인하는 데일리 브리핑 라운지",
  manifest: "/manifest.webmanifest",
  appleWebApp: {
    capable: true,
    title: "AI Daily Brief",
    statusBarStyle: "default",
  },
  icons: {
    icon: [
      { url: "/icons/desktop/favicon.ico", sizes: "any" },
      { url: "/icons/desktop/favicon-16x16.png", sizes: "16x16", type: "image/png" },
      { url: "/icons/desktop/favicon-32x32.png", sizes: "32x32", type: "image/png" },
      { url: "/icons/desktop/favicon-48x48.png", sizes: "48x48", type: "image/png" },
      { url: "/icons/android/icon-192x192.png", sizes: "192x192", type: "image/png" },
      { url: "/icons/desktop/icon-256x256.png", sizes: "256x256", type: "image/png" },
      { url: "/icons/android/icon-512x512.png", sizes: "512x512", type: "image/png" },
    ],
    shortcut: ["/icons/desktop/favicon.ico"],
    apple: [
      { url: "/icons/ios/apple-touch-icon-180x180.png", sizes: "180x180", type: "image/png" },
      { url: "/icons/ios/apple-touch-icon-167x167.png", sizes: "167x167", type: "image/png" },
      { url: "/icons/ios/apple-touch-icon-152x152.png", sizes: "152x152", type: "image/png" },
      { url: "/icons/ios/apple-touch-icon-120x120.png", sizes: "120x120", type: "image/png" },
    ],
  },
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="ko" suppressHydrationWarning>
      <body className="antialiased">{children}</body>
    </html>
  );
}
