import type { Metadata } from "next";
import "@/styles/account.css";

export const metadata: Metadata = { title: "Conta" };

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
