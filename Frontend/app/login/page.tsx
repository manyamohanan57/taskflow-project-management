import { AuthScreen } from "@/components/auth";

export default async function LoginPage({
  searchParams,
}: {
  searchParams: Promise<{ registered?: string | string[] }>;
}) {
  const { registered } = await searchParams;
  return <AuthScreen mode="login" registered={registered === "1"} />;
}
