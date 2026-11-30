import { useNavigate } from "react-router-dom";
import { TimerOff } from "lucide-react";
import { StatusScreen } from "@/components/ui/StatusScreen";
import { Button } from "@/components/ui/Button";

export default function SessionExpiredPage() {
  const navigate = useNavigate();
  return (
    <StatusScreen
      icon={TimerOff}
      title="Session expired"
      description="For your security, your session has ended. Sign in again to continue."
      action={<Button onClick={() => navigate("/login")}>Sign in again</Button>}
    />
  );
}
