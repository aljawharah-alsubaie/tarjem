import type { Metadata } from "next";
import Header from "@/components/Header";
import "./globals.css";

export const metadata: Metadata = {
  title: "ترجِم — تفريغ وتلخيص التسجيلات العربية",
  description: "حوّل تسجيلاتك الصوتية إلى نص وملخص، واسأل عن أي شي انقال فيها.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ar" dir="rtl">
      <body>
        <Header />
        <main className="container">{children}</main>
      </body>
    </html>
  );
}
