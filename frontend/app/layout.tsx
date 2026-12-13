import type { Metadata } from "next";
import { Suspense } from "react";
import { RouteHistoryTracker } from "@/components/navigation/route-history";
import "./globals.css";
import "../styles/home.css";
import "../styles/navigation.css";

export const metadata: Metadata = {
  title: {
    default: "Trust the Prompt — Seu talento tech, colocado à prova",
    template: "%s · Trust the Prompt",
  },
  description:
    "Avaliação técnica pelo código que você escreve. Três trilhas, um desafio real e clareza para o próximo passo.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="pt-BR">
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="" />
        <link
          href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500&family=Newsreader:opsz,wght@6..72,500;6..72,600&family=Outfit:wght@400;500;600&display=swap"
          rel="stylesheet"
        />
      </head>
      <body>
        <Suspense fallback={null}>
          <RouteHistoryTracker />
        </Suspense>
        {children}
      </body>
    </html>
  );
}
