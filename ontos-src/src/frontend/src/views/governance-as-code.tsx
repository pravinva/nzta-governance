import { useEffect } from 'react';
import useBreadcrumbStore from '@/stores/breadcrumb-store';

// Static diagrams that explain the NZTA governance-as-code process.
// The page is served from /static/governance-as-code.html (copied from public/).
export default function GovernanceAsCode() {
  const setStaticSegments = useBreadcrumbStore((state) => state.setStaticSegments);
  const setDynamicTitle = useBreadcrumbStore((state) => state.setDynamicTitle);

  useEffect(() => {
    setStaticSegments([]);
    setDynamicTitle('How It Works');
    return () => {
      setStaticSegments([]);
      setDynamicTitle(null);
    };
  }, [setStaticSegments, setDynamicTitle]);

  return (
    <iframe
      title="NZTA Governance as Code"
      src="/static/governance-as-code.html"
      className="w-full rounded-lg border bg-white"
      style={{ height: 'calc(100vh - 7rem)', minHeight: 600 }}
    />
  );
}
