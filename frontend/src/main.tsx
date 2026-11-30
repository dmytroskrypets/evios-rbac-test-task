import {
  MutationCache,
  QueryCache,
  QueryClient,
  QueryClientProvider,
} from "@tanstack/react-query"
import { createRouter, RouterProvider } from "@tanstack/react-router"
import { AxiosError } from "axios"
import { StrictMode } from "react"
import ReactDOM from "react-dom/client"
import { toast } from "sonner"
import { client } from "./client/client.gen"
import { ThemeProvider } from "./components/theme-provider"
import { Toaster } from "./components/ui/sonner"
import "./index.css"
import { routeTree } from "./routeTree.gen"

client.setConfig({
  baseURL: import.meta.env.VITE_API_URL ?? "",
  auth: () => localStorage.getItem("access_token") || "",
})

// 401 = not authenticated (bad/expired token, deleted or deactivated user):
// drop the token and go to the login page.
// 403 = authenticated but not allowed: keep the session, tell the user,
// refetch /users/me in case their role changed, then re-run the current
// route's guard so a page they lost access to redirects.
const isAuthError = (error: Error) =>
  error instanceof AxiosError &&
  [401, 403].includes(error.response?.status ?? 0)

const handleApiError = (error: Error, showForbiddenToast = true) => {
  if (!(error instanceof AxiosError)) return
  const status = error.response?.status
  if (status === 401) {
    localStorage.removeItem("access_token")
    window.location.href = "/login"
  } else if (status === 403) {
    if (showForbiddenToast) {
      toast.error("Access denied", {
        id: "forbidden",
        description: "You don't have permission to do that.",
      })
    }
    queryClient
      .invalidateQueries({ queryKey: ["currentUser"] })
      .then(() => router.invalidate())
  }
}
const queryClient: QueryClient = new QueryClient({
  defaultOptions: {
    queries: {
      // Auth errors won't fix themselves; fail fast so 401 logs out at once.
      retry: (failureCount, error) => !isAuthError(error) && failureCount < 3,
    },
  },
  queryCache: new QueryCache({
    onError: (error) => handleApiError(error),
  }),
  mutationCache: new MutationCache({
    // Mutations with their own onError already show the error message.
    onError: (error, _variables, _context, mutation) =>
      handleApiError(error, !mutation.options.onError),
  }),
})

const router = createRouter({ routeTree, context: { queryClient } })
declare module "@tanstack/react-router" {
  interface Register {
    router: typeof router
  }
}

ReactDOM.createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <ThemeProvider defaultTheme="dark" storageKey="vite-ui-theme">
      <QueryClientProvider client={queryClient}>
        <RouterProvider router={router} />
        <Toaster richColors closeButton />
      </QueryClientProvider>
    </ThemeProvider>
  </StrictMode>,
)
