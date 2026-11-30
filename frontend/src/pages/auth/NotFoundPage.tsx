import { useNavigate } from "react-router-dom";
import { Compass } from "lucide-react";
import { useAuth } from "@/app/AuthContext";
import { homePathForRole } from "@/app/roleUtils";
import { StatusScreen } from "@/components/ui/StatusScreen";
import { Button } from "@/components/ui/Button";

export default function NotFoundPage() {
  const navigate = useNavigate();
  const { session } = useAuth();
  const home = session.status === "authenticated" ? homePathForRole(session.user.role) : "/login";
  return (
    <StatusScreen
      icon={Compass}
      title="Page not found"
      description="That page doesn't exist."
      action={<Button onClick={() => navigate(home)}>Take me back</Button>}
    />
  );
}
