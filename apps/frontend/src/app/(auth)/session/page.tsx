import { ResumeSession } from "@/components/auth/resume-session";

export const metadata = { title: "Signing in" };

export default async function SessionPage({
  searchParams,
}: {
  searchParams: Promise<{ next?: string }>;
}) {
  return <ResumeSession next={(await searchParams).next} />;
}
