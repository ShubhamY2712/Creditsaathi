import type { Metadata } from "next";
import Sidebar from "@/components/Sidebar";
import Providers from "./providers";
import "./globals.css";

export const metadata: Metadata = {
  title: "CreditSaathi",
  description: "Credit decisions for applicants with thin or no credit history.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en-IN">
      <body className="min-h-screen bg-page text-text antialiased">
        <Providers>
          <div className="flex min-h-screen flex-col md:flex-row">
            <Sidebar />
            <main className="min-w-0 flex-1 px-4 py-6 md:px-8 md:py-8 lg:px-12">
              <div className="max-w-[1120px]">{children}</div>
            </main>
          </div>
        </Providers>
      </body>
    </html>
  );
}
