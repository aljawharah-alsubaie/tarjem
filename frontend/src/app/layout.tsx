import type { Metadata } from "next";
import Header from "@/components/Header";
import { LanguageProvider } from "@/lib/i18n";
import "./globals.css";

export const metadata: Metadata = {
  title: "Tarjem · ترجِم",
  description:
    "Arabic and English recordings to transcript, summary and grounded answers · حوّل تسجيلاتك إلى نص وملخص وأجوبة",
};

// The page starts in Arabic (right-to-left). LanguageProvider switches
// <html lang dir> in the browser when the user picks English.
export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ar" dir="rtl" suppressHydrationWarning>
      <body>
        <LanguageProvider>
          <Header />
          <main className="container">{children}</main>
        </LanguageProvider>
      </body>
    </html>
  );
}
