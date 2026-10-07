import type { Metadata } from "next";
import { AddDataView } from "@/components/views/add-data-view";

export const metadata: Metadata = { title: "Add new data | Care Potential Dashboard" };

export default function Page() {
  return <AddDataView />;
}
