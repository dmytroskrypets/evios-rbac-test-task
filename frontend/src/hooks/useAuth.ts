import {
  type QueryClient,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query"
import { redirect, useNavigate } from "@tanstack/react-router"

import {
  type Body_login_login_access_token as AccessToken,
  LoginService,
  type Permission,
  type UserMe,
  type UserRegister,
  UsersService,
} from "@/client"
import { handleError } from "@/utils"
import useCustomToast from "./useCustomToast"

const isLoggedIn = () => {
  return localStorage.getItem("access_token") !== null
}

// Access info comes only from /users/me (role + permissions, computed by the
// backend); the frontend never maps roles to permissions itself.
const currentUserQueryOptions = {
  queryKey: ["currentUser"],
  queryFn: async () => (await UsersService.readUserMe()).data,
}

const hasPermission = (
  user: UserMe | null | undefined,
  permission: Permission,
): boolean => user?.permissions.includes(permission) ?? false

// Route guard for beforeLoad: always refetches /users/me (staleTime: 0), so a
// role change is picked up on navigation; unauthorized -> redirect to "/".
const requirePermission = async (
  queryClient: QueryClient,
  permission: Permission,
) => {
  const user = await queryClient.fetchQuery({
    ...currentUserQueryOptions,
    staleTime: 0,
  })
  if (!hasPermission(user, permission)) {
    throw redirect({ to: "/" })
  }
}

const useAuth = () => {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const { showErrorToast } = useCustomToast()

  const { data: user } = useQuery<UserMe | null, Error>({
    ...currentUserQueryOptions,
    enabled: isLoggedIn(),
  })

  const can = (permission: Permission) => hasPermission(user, permission)

  const signUpMutation = useMutation({
    mutationFn: (data: UserRegister) =>
      UsersService.registerUser({ body: data }),
    onSuccess: () => {
      navigate({ to: "/login" })
    },
    onError: handleError.bind(showErrorToast),
    onSettled: () => {
      queryClient.invalidateQueries({ queryKey: ["users"] })
    },
  })

  const login = async (data: AccessToken) => {
    const response = await LoginService.loginAccessToken({
      body: data,
    })
    localStorage.setItem("access_token", response.data.access_token)
    // Never show the previous user's role/permissions to the new one.
    queryClient.removeQueries({ queryKey: currentUserQueryOptions.queryKey })
  }

  const loginMutation = useMutation({
    mutationFn: login,
    onSuccess: () => {
      navigate({ to: "/" })
    },
    onError: handleError.bind(showErrorToast),
  })

  const logout = () => {
    localStorage.removeItem("access_token")
    queryClient.removeQueries({ queryKey: currentUserQueryOptions.queryKey })
    navigate({ to: "/login" })
  }

  return {
    signUpMutation,
    loginMutation,
    logout,
    user,
    can,
  }
}

export { currentUserQueryOptions, isLoggedIn, requirePermission }
export default useAuth
