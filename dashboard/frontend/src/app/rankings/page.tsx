import type { Metadata } from "next";
import { RankingsView } from "@/components/views/rankings-view";

export const metadata: Metadata = { title: "Rankings | Care Potential Dashboard" };

export default function Page() {
  return <RankingsView />;
}
