import { useNavigate } from "react-router-dom";
import { ShieldAlert } from "lucide-react";
import { useAuth } from "@/app/AuthContext";
import { homePathForRole } from "@/app/roleUtils";
import { StatusScreen } from "@/components/ui/StatusScreen";
import { Button } from "@/components/ui/Button";

export default function ForbiddenPage() {
  const navigate = useNavigate();
  const { session } = useAuth();
  const home = session.status === "authenticated" ? homePathForRole(session.user.role) : "/login";
  return (
    <StatusScreen
      icon={ShieldAlert}
      tone="critical"
      title="Access denied"
      description="Your role doesn't have permission to view this page."
      action={<Button onClick={() => navigate(home)}>Back to my dashboard</Button>}
    />
  );
}
