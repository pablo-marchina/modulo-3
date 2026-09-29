import type { Metadata } from "next";
import { ModelView } from "@/components/views/model-view";

export const metadata: Metadata = { title: "Model and method | Care Potential Dashboard" };

export default function Page() {
  return <ModelView />;
}
