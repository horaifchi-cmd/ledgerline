// Draft · needs legal review (docs/legal/README.md).
import { LegalPage } from "@/components/legal-page";
import { termsOfService } from "@/lib/legal";

export const metadata = { title: "Terms of Service" };
// Read the operator settings when the page is requested, not when it is built.
export const dynamic = "force-dynamic";

export default function Page() {
  return <LegalPage doc={termsOfService()} />;
}
