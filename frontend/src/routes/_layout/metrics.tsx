import { useSuspenseQuery } from "@tanstack/react-query"
import { createFileRoute } from "@tanstack/react-router"
import { Suspense } from "react"

import { MetricsService } from "@/client"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import { requirePermission } from "@/hooks/useAuth"

export const Route = createFileRoute("/_layout/metrics")({
  component: Metrics,
  beforeLoad: ({ context }) =>
    requirePermission(context.queryClient, "metrics:read"),
  head: () => ({
    meta: [
      {
        title: "Metrics - FastAPI Template",
      },
    ],
  }),
})

function MetricCard({ title, value }: { title: string; value: number }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-sm font-medium text-muted-foreground">
          {title}
        </CardTitle>
      </CardHeader>
      <CardContent className="text-2xl font-bold">{value}</CardContent>
    </Card>
  )
}

function MetricsContent() {
  const { data } = useSuspenseQuery({
    queryKey: ["metrics"],
    queryFn: async () => (await MetricsService.readMetrics()).data,
  })

  return (
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
      <MetricCard title="Total users" value={data.total_users} />
      <MetricCard title="Active users" value={data.active_users} />
      <MetricCard title="Inactive users" value={data.inactive_users} />
      <MetricCard title="Admins" value={data.users_by_role.admin ?? 0} />
      <MetricCard title="Managers" value={data.users_by_role.manager ?? 0} />
      <MetricCard title="Members" value={data.users_by_role.member ?? 0} />
    </div>
  )
}

function Metrics() {
  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Metrics</h1>
        <p className="text-muted-foreground">User overview (stub)</p>
      </div>
      <Suspense fallback={<Skeleton className="h-32 w-full" />}>
        <MetricsContent />
      </Suspense>
    </div>
  )
}
