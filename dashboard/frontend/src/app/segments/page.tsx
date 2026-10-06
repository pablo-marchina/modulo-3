import type { Metadata } from "next";
import { SegmentsView } from "@/components/views/segments-view";

export const metadata: Metadata = { title: "Segments | Care Potential Dashboard" };

export default function Page() {
  return <SegmentsView />;
}
