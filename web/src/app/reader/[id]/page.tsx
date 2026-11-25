import { Reader } from "@/components/reader";

// In Next 16, route `params` is a Promise — await it before use.
export default async function ReaderPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  return <Reader documentId={Number(id)} />;
}
