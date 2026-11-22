import type { Metadata } from "next";
import "./globals.css";
import Navbar from "@/components/Navbar";

export const metadata: Metadata = {
  metadataBase: new URL(process.env.NEXT_PUBLIC_SITE_URL || "https://creator-ai-studio-6n8e.vercel.app"),
  title: {default:"HemLLM Creator Studio",template:"%s | HemLLM Creator Studio"},
  description: "Create Your Story. Your Voice. Your Way. Edit long videos, create Shorts, review content rights and export your work.",
  icons: {icon:"/icon.svg"},
  openGraph: {title:"HemLLM Creator Studio",description:"Create Your Story. Your Voice. Your Way.",type:"website",siteName:"HemLLM Creator Studio"},
  twitter: {card:"summary_large_image",title:"HemLLM Creator Studio"},
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="dark">
      <body className="min-h-screen bg-[#090a0f] text-gray-100 antialiased selection:bg-indigo-500 selection:text-white">
        <Navbar />
        <main className="min-h-[calc(100vh-4rem)]">{children}</main>
        <footer className="border-t border-white/10 px-6 py-8 text-sm text-gray-400"><div className="mx-auto max-w-7xl flex flex-wrap gap-5 justify-between"><span>Powered by HemLLM</span><nav className="flex flex-wrap gap-5"><a href="/copyright">Copyright Center</a><a href="/policies">Privacy, terms & reporting</a><a href="/about">About</a></nav></div></footer>
      </body>
    </html>
  );
}
