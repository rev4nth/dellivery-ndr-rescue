import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

type EmptyWorkspaceProps = {
  title: string;
  description: string;
};

export function EmptyWorkspace({ title, description }: EmptyWorkspaceProps) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
        <CardDescription>{description}</CardDescription>
      </CardHeader>
      <CardContent>
        <div className="rounded-lg border border-dashed border-border bg-muted/40 px-4 py-10 text-center text-sm text-muted-foreground">
          No records are available in this foundation build.
        </div>
      </CardContent>
    </Card>
  );
}
