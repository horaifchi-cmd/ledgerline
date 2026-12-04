// Draft · needs legal review (docs/legal/README.md).
import { LegalPage } from "@/components/legal-page";
import { riskDisclaimer } from "@/lib/legal";

export const metadata = { title: "Risk Disclaimer" };
// Read the operator settings when the page is requested, not when it is built.
export const dynamic = "force-dynamic";

export default function Page() {
  return <LegalPage doc={riskDisclaimer()} />;
}
