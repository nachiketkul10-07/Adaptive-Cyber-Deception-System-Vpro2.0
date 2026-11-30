import { useNavigate } from "react-router-dom";
import { ShieldOff } from "lucide-react";
import { StatusScreen } from "@/components/ui/StatusScreen";
import { Button } from "@/components/ui/Button";

export default function UnauthorizedPage() {
  const navigate = useNavigate();
  return (
    <StatusScreen
      icon={ShieldOff}
      title="Sign in required"
      description="You need to sign in to access ADCS."
      action={<Button onClick={() => navigate("/login")}>Go to sign in</Button>}
    />
  );
}
