import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

const PIPELINE = [
  { step: "Ingest", detail: "PDFs, URLs, arXiv and RSS land in the library." },
  { step: "Extract", detail: "Text pulled page by page, with metadata." },
  { step: "Index", detail: "Pages chunked and embedded into pgvector." },
  { step: "Retrieve", detail: "The closest passages to your question come back." },
  { step: "Answer", detail: "Grounded replies that cite the page — or say it isn't there." },
  { step: "Read", detail: "The document on the left, a chat beside it on the right." },
];

export default function Home() {
  return (
    <main className="mx-auto flex min-h-screen max-w-3xl flex-col gap-10 px-4 py-16">
      <header className="flex flex-col gap-4">
        <div className="flex items-center gap-3">
          <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl">
            AI Research Radar
          </h1>
          <Badge variant="secondary">v0.1 · skeleton</Badge>
        </div>
        <p className="text-muted-foreground text-lg">
          A personal reading desk for AI news and research. It pulls in new lab
          posts and papers, takes any PDF or link you drop in, and lets you read
          each one with a chat beside it that answers only from that document and
          cites the page.
        </p>
      </header>

      <section className="grid gap-4 sm:grid-cols-2">
        {PIPELINE.map(({ step, detail }) => (
          <Card key={step}>
            <CardHeader>
              <CardTitle className="text-base">{step}</CardTitle>
              <CardDescription>{detail}</CardDescription>
            </CardHeader>
          </Card>
        ))}
      </section>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">Status</CardTitle>
          <CardDescription>Milestone M0 — repo and skeleton.</CardDescription>
        </CardHeader>
        <CardContent className="text-muted-foreground text-sm">
          The reader and library arrive in M4. For now this page just proves the
          frontend builds and runs. The API&apos;s health check lives at{" "}
          <code className="bg-muted rounded px-1 py-0.5">/health</code>.
        </CardContent>
      </Card>
    </main>
  );
}
