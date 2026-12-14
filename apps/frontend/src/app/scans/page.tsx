import { ApiUnavailable } from "@/components/api-unavailable";
import { PageHeader } from "@/components/page-header";
import { ScanDialog } from "@/components/scans/scan-dialog";
import { ScanHistoryView } from "@/components/scans/scan-history-view";
import { DataSourceBadge } from "@/components/ui/data-source-badge";
import { fetchApi, type ScanHistory } from "@/lib/api";

export const dynamic = "force-dynamic";
export const metadata = { title: "Scan History" };

export default async function ScansPage() {
  const result = await fetchApi<ScanHistory>("/scans?limit=50");

  return (
    <div className="space-y-5">
      <PageHeader
        title="Scan History"
        description="Every stored scan, its coverage report and its findings. Data comes directly from the local scanner."
        badge={<DataSourceBadge kind="live" />}
        actions={<ScanDialog />}
      />

      {result.data ? (
        <ScanHistoryView scans={result.data.items} />
      ) : (
        <ApiUnavailable message={result.error} />
      )}
    </div>
  );
}
