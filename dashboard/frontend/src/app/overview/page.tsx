import type { Metadata } from "next";
import { OverviewView } from "@/components/views/overview-view";

export const metadata: Metadata = { title: "Overview | Care Potential Dashboard" };

export default function Page() {
  return <OverviewView />;
}
