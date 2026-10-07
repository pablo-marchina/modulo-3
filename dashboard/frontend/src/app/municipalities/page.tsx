import type { Metadata } from "next";
import { MunicipalitiesView } from "@/components/views/municipalities-view";

export const metadata: Metadata = { title: "Municipalities | Care Potential Dashboard" };

export default function Page() {
  return <MunicipalitiesView />;
}
