import type { Metadata } from "next";
import { PlansView } from "@/components/views/plans-view";

export const metadata: Metadata = { title: "Plans by city | Care Potential Dashboard" };

export default function Page() {
  return <PlansView />;
}
