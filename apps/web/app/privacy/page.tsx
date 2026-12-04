// Draft · needs legal review (docs/legal/README.md).
import { LegalPage } from "@/components/legal-page";
import { privacyPolicy } from "@/lib/legal";

export const metadata = { title: "Privacy Policy" };
// Read the operator settings when the page is requested, not when it is built.
export const dynamic = "force-dynamic";

export default function Page() {
  return <LegalPage doc={privacyPolicy()} />;
}
