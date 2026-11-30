import type { Role } from "@/client"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"

// Just the selectable values; what each role may do is decided by the backend.
export const ROLES: [Role, ...Role[]] = ["member", "manager", "admin"]

interface RoleSelectProps {
  value: Role | undefined
  onChange: (value: Role) => void
  id?: string
}

export function RoleSelect({ value, onChange, ...props }: RoleSelectProps) {
  return (
    <Select value={value} onValueChange={(v) => onChange(v as Role)}>
      <SelectTrigger className="w-full" {...props}>
        <SelectValue placeholder="Select a role" />
      </SelectTrigger>
      <SelectContent>
        {ROLES.map((role) => (
          <SelectItem key={role} value={role} className="capitalize">
            {role}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  )
}
